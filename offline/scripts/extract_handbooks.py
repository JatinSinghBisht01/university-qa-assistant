"""Extract the selectable text and ruled tables in the Meridian Vale handbooks."""

import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]


def extract_page(page):
    """Read text positions and the shaded row rectangles used by these PDFs."""
    spans = []
    bands = []
    styles = {}
    font = ""
    size = 0
    fill = ()
    position = (0, 0)
    fonts = page["/Resources"]["/Font"].get_object()

    def graphics(operator, args, cm, tm):
        nonlocal fill, position, font, size
        if operator == b"Tf":
            font, size = str(args[0]), float(args[1])
        if operator == b"Tf" and fonts[args[0]].get_object().get("/Encoding") != "/WinAnsiEncoding":
            raise ValueError("Unsupported font encoding for this handbook layout")
        if operator == b"Tm":
            position = (float(args[4]), float(args[5]))
        elif operator == b"Tj":
            item = args[0]
            raw = item.original_bytes if hasattr(item, "original_bytes") else bytes(item)
            styles[position] = (font, size)
            spans.append((*position, raw.decode("cp1252")))
        if operator == b"rg":
            fill = tuple(map(float, args))
        elif operator == b"re":
            x, y, width, height = map(float, args)
            if height > 5 and fill in {(0.88, 0.94, 0.92), (0.96, 0.97, 0.98), (1, 1, 1)}:
                bands.append((x, y, width, height, fill == (0.88, 0.94, 0.92)))

    page.extract_text(visitor_operand_before=graphics)
    if not spans:
        raise ValueError("Page has no selectable text")
    events = []
    columns = []
    for x, y, width, height, header in sorted(bands, key=lambda b: -b[1]):
        cells = {}
        remaining = []
        for sx, sy, text in spans:
            if x <= sx < x + width and y < sy <= y + height:
                cells.setdefault(sx, []).append((sy, text))
            else:
                remaining.append((sx, sy, text))
        spans = remaining
        values = {sx: " ".join(t for _, t in sorted(lines, reverse=True))
                  for sx, lines in sorted(cells.items())}
        if header:
            columns = list(values.items())
            events.append((y + height, x, {"type": "table_header", "columns": list(values.values())}))
        else:
            if not columns or not values.keys() <= dict(columns).keys():
                raise ValueError(f"Table alignment at {y}: {columns=} {values=}")
            events.append((y + height, x, {"type": "table_row",
                          "cells": {label: values.get(sx, "") for sx, label in columns}}))
    events.extend((y, x, {"type": "text", "text": text, "y": y,
                          "font": styles[x, y][0], "size": styles[x, y][1]}) for x, y, text in spans)
    return [block for _, _, block in sorted(events, key=lambda e: (-e[0], e[1]))]


def main():
    sources = sorted((ROOT / "data").glob("*.pdf"))
    if not sources:
        raise SystemExit("No PDFs found in offline/data/")
    output = ROOT / "extracted" / "pages.jsonl"
    output.parent.mkdir(exist_ok=True)
    count = 0
    with NamedTemporaryFile(dir=output.parent, delete=False, mode="w", encoding="utf-8") as stream:
        temp = Path(stream.name)
        try:
            for source in sources:
                cycle = re.search(r'(\d{4}-\d{2})$', source.stem)
                for number, page in enumerate(PdfReader(source).pages, 1):
                    record = {"file": source.name, "page": number,
                              "academic_year": cycle[1] if cycle else None,
                              "blocks": extract_page(page)}
                    stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                    count += 1
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    temp.replace(output)
    print(f"Wrote {count} pages from {len(sources)} PDFs to {output}")


if __name__ == "__main__":
    main()
