"""Build an atomic SQLite snapshot of the Meridian Vale passages and vectors."""
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "extracted/pages.jsonl"
INDEX = ROOT / "index/handbooks.sqlite3"


def page_blocks(page):
    """Join PDF line wraps while retaining original paragraph and heading breaks."""
    lines = []
    previous = None
    for block in page["blocks"]:
        if block["type"] == "text" and "y" not in block:
            raise ValueError("Run scripts/extract_handbooks.py to refresh layout metadata")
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
            ["swift", "-module-cache-path", str(cache), str(ROOT / "scripts/embed.swift")],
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


if __name__ == "__main__":
    build()
