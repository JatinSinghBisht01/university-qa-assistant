"""Build an atomic SQLite snapshot of the Meridian Vale passages and vectors."""
import argparse
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import sqlite3
import struct
import subprocess
import tempfile

from meridian_qa.config import EMBEDDING_HELPER, INDEX as RUNTIME_INDEX

OFFLINE = Path(__file__).resolve().parents[1]
INDEX = OFFLINE / "index" / "handbooks.sqlite3"
SOURCE = OFFLINE / "extracted" / "pages.jsonl"


def page_blocks(page):
    """Join PDF line wraps while retaining original paragraph and heading breaks."""
    lines = []
    previous = None
    for block in page["blocks"]:
        if block["type"] == "text" and "y" not in block:
            raise ValueError("Run offline/scripts/extract_handbooks.py to refresh layout metadata")
        if block["type"] == "text" and not 35 < block["y"] < 805:
            continue
        if block["type"] == "text":
            kind = "heading" if block["font"] == "/F3" else "subheading" if block["font"] == "/F2" and block["size"] >= 12 else "text"
            if previous and kind == previous[0] and 0 < previous[1] - block["y"] <= block["size"] + 4:
                lines.append(block["text"])
                previous = kind, block["y"]
                continue
        if lines:
            yield previous[0], " ".join(lines)
        lines = []
        previous = None
        if block["type"] == "table_row":
            yield "table_row", block["cells"]
        elif block["type"] == "text":
            lines = [block["text"]]
            previous = kind, block["y"]
    if lines:
        yield previous[0], " ".join(lines)


def records(pages):
    current = None
    for page in pages:
        file = page["file"]
        if file != current:
            current = file
            section = subsection = ""
        if page["page"] == 1 and "Admissions" not in file:
            continue  # The other handbooks start with a contents page.
        title = file.removeprefix("Meridian_Vale_").split("_2027")[0].replace("_", " ")
        page_code = ""
        for kind, value in page_blocks(page):
            if kind == "heading":
                section, subsection = value, ""
                continue
            if kind == "subheading":
                subsection = value
                continue
            if kind == "table_row":
                body = " | ".join(f"{key}: {v}" for key, v in value.items())
            else:
                body = value
                if "Programmes" in file and (code := re.match(r'^(BT|MT|PHD)-[A-Z-]+(?= \|)', body)):
                    page_code = code[0]
            if not section:
                continue
            context = " / ".join(filter(None, (title, section, subsection, page_code)))
            yield (file, page["page"], page["academic_year"], section, subsection,
                   kind, context + "\n" + body)


def build():
    raw = SOURCE.read_bytes()
    rows = list(records(map(json.loads, raw.splitlines())))
    if not rows:
        raise ValueError("No indexable records")
    INDEX.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=INDEX.parent) as tmp:
        cache = Path(tempfile.gettempdir()) / "meridian-swift-cache"
        result = subprocess.run(
            ["swift", "-module-cache-path", str(cache), str(EMBEDDING_HELPER)],
            input=json.dumps([row[-1] for row in rows]), text=True, stdout=subprocess.PIPE, check=True)
        batch = json.loads(result.stdout)
        dest = Path(tmp) / INDEX.name
        db = sqlite3.connect(dest)
        try:
            db.executescript("""
                CREATE TABLE passages(id INTEGER PRIMARY KEY, file TEXT, page INTEGER,
                  academic_year TEXT, section TEXT, subsection TEXT, kind TEXT, text TEXT, vector BLOB);
                CREATE VIRTUAL TABLE keywords USING fts5(text, content='passages', content_rowid='id');
                CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT);
            """)
            dim = batch["dimension"]
            for row, vector in zip(rows, batch["vectors"], strict=True):
                norm = math.sqrt(sum(x*x for x in vector))
                if not norm or not math.isfinite(norm):
                    raise ValueError("Invalid embedding")
                packed = struct.pack(f"<{dim}f", *(x/norm for x in vector))
                db.execute("INSERT INTO passages VALUES(NULL,?,?,?,?,?,?,?,?)", (*row, packed))
            db.execute("INSERT INTO keywords(keywords) VALUES('rebuild')")
            db.executemany("INSERT INTO metadata VALUES(?,?)", {
                "model": "Apple NLEmbedding English sentence embedding", "revision": batch["revision"],
                "dimension": dim, "source_sha256": hashlib.sha256(raw).hexdigest()}.items())
            db.commit()
        finally:
            db.close()
        dest.replace(INDEX)
    print(f"Indexed {len(rows)} passages with {dim}-dimensional vectors in {INDEX}")


def publish():
    """Validate the staged copy and replace the live index atomically."""
    if not INDEX.is_file():
        raise SystemExit("Build the offline index before publishing.")
    RUNTIME_INDEX.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=RUNTIME_INDEX.parent) as tmp:
        staged = Path(tmp) / INDEX.name
        shutil.copyfile(INDEX, staged)
        with closing(sqlite3.connect(staged.as_uri() + "?mode=ro", uri=True)) as db:
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise SystemExit("The offline index failed SQLite validation.")
            if not db.execute("SELECT count(*) FROM passages").fetchone()[0]:
                raise SystemExit("The offline index contains no passages.")
            db.execute("SELECT value FROM metadata WHERE key = 'dimension'").fetchone()
            db.execute("SELECT rowid FROM keywords WHERE keywords MATCH 'university' LIMIT 1").fetchone()
        staged.replace(RUNTIME_INDEX)
    print(f"Published {RUNTIME_INDEX}. Restart the API to reload the index.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Publish the existing offline index to the app.")
    if parser.parse_args().publish:
        publish()
    else:
        build()
