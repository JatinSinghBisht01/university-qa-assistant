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
import tempfile

from meridian_qa.config import INDEX as RUNTIME_INDEX
from meridian_qa.retrieval.embeddings import OllamaEmbeddings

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


def build(output=INDEX):
    raw = SOURCE.read_bytes()
    rows = list(records(map(json.loads, raw.splitlines())))
    if not rows:
        raise ValueError("No indexable records")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        embedder = OllamaEmbeddings.from_env()
        metadata = embedder.metadata()
        vectors = []
        for offset in range(0, len(rows), 32):
            texts = [row[-1] for row in rows[offset:offset + 32]]
            vectors.extend(embedder.embed(texts, prefix=metadata["document_prefix"]))
        if metadata != embedder.metadata():
            raise ValueError("Embedding model changed during the index build.")
        dim = len(vectors[0])
        if any(len(vector) != dim for vector in vectors):
            raise ValueError("Embedding dimensions changed during the index build.")
        dest = Path(tmp) / output.name
        db = sqlite3.connect(dest)
        try:
            db.executescript("""
                CREATE TABLE passages(id INTEGER PRIMARY KEY, file TEXT, page INTEGER,
                  academic_year TEXT, section TEXT, subsection TEXT, kind TEXT, text TEXT, vector BLOB);
                CREATE VIRTUAL TABLE keywords USING fts5(text, content='passages', content_rowid='id');
                CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT);
            """)
            for row, vector in zip(rows, vectors, strict=True):
                norm = math.sqrt(sum(x*x for x in vector))
                if not norm or not math.isfinite(norm):
                    raise ValueError("Invalid embedding")
                packed = struct.pack(f"<{dim}f", *(x/norm for x in vector))
                db.execute("INSERT INTO passages VALUES(NULL,?,?,?,?,?,?,?,?)", (*row, packed))
            db.execute("INSERT INTO keywords(keywords) VALUES('rebuild')")
            db.executemany("INSERT INTO metadata VALUES(?,?)", {
                **metadata,
                "dimension": dim, "source_sha256": hashlib.sha256(raw).hexdigest()}.items())
            db.commit()
        finally:
            db.close()
        dest.replace(output)
    print(f"Indexed {len(rows)} passages with {dim}-dimensional vectors in {output}")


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
            metadata = dict(db.execute("SELECT key,value FROM metadata"))
            OllamaEmbeddings.from_env().validate_index(metadata)
            dimension = int(metadata["dimension"])
            if dimension < 1 or db.execute(
                "SELECT 1 FROM passages WHERE vector IS NULL OR length(vector) != ? LIMIT 1",
                (dimension * 4,),
            ).fetchone():
                raise SystemExit("The offline index contains incompatible vectors.")
            if not db.execute("SELECT rowid FROM keywords WHERE keywords MATCH 'admissions' LIMIT 1").fetchone():
                raise SystemExit("The offline index failed the handbook keyword lookup check.")
        staged.replace(RUNTIME_INDEX)
    print(f"Published {RUNTIME_INDEX}. Restart the API to reload the index.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Publish the existing offline index to the app.")
    parser.add_argument("--output", type=Path, help="Build an isolated candidate index at this path.")
    args = parser.parse_args()
    if args.publish:
        if args.output is not None:
            parser.error("--output applies to builds only.")
        publish()
    else:
        build(args.output or INDEX)
