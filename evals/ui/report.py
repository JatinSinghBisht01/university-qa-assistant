"""Create a Word report from Playwright's saved scenario results and screenshots."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys

from docx import Document
from docx.shared import Inches, Pt, RGBColor


def picture(document, path):
    with path.open("rb") as image:
        header = image.read(24)
    width, height = struct.unpack(">II", header[16:24])
    # Fit tall answers and expanded evidence on a page without cropping.
    display_width = min(6.5, 7.7 * width / height)
    document.add_picture(str(path), width=Inches(display_width))


def create_report(manifest):
    run = json.loads(manifest.read_text(encoding="utf-8"))
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
    for name in ("Normal", "Title", "Heading 1", "Heading 2", "Caption"):
        font = document.styles[name].font
        font.name = "Times New Roman"
        font.color.rgb = RGBColor(0, 0, 0)
    normal = document.styles["Normal"]
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.1
    normal.paragraph_format.space_after = Pt(6)
    document.styles["Title"].font.size = Pt(19)
    document.styles["Heading 1"].font.size = Pt(15)
    document.styles["Heading 2"].font.size = Pt(13)

    document.add_heading("Meridian Vale UI Evaluation", 0)
    document.add_paragraph(f"Started {run['started_at']}  |  {run['url']}")
    results = run["results"]
    counts = Counter(result["outcome"] for result in results)
    document.add_paragraph(
        f"{len(results)} of {run['expected_cases']} scenarios recorded. "
        f"{counts['pass']} passed, {counts['fail']} failed, and {counts['error']} had execution errors."
    )
    if run.get("error"):
        document.add_heading("Run error", level=1)
        document.add_paragraph(run["error"].splitlines()[0])
    for result in results:
        document.add_page_break()
        document.add_heading(f"{result['id']}  {result['outcome'].upper()}", level=1)
        document.add_paragraph(f"Scenario type  {result['scenario'].replace('_', ' ')}")
        document.add_heading("Inputs", level=2)
        for turn, question in enumerate(result["inputs"], 1):
            document.add_paragraph(f"{turn}. {question}")
        document.add_heading(f"Expected response ({result['expected_response']})", level=2)
        document.add_paragraph(result["expected_answer"])
        if result.get("reply"):
            document.add_heading("Observed reply", level=2)
            document.add_paragraph(result["reply"])
        if result.get("grade"):
            document.add_heading("UI grade", level=2)
            document.add_paragraph(result["grade"])
        if result.get("error"):
            document.add_heading(f"Execution error during {result.get('stage', 'test')}", level=2)
            document.add_paragraph(result["error"].splitlines()[0])
        for key, caption in (
            ("answer_screenshot", "Answer and handbook sources"),
            ("evaluation_screenshot", "Saved reply evaluation"),
            ("error_screenshot", "UI at the time of the error"),
        ):
            if filename := result.get(key):
                document.add_page_break()
                document.add_heading(f"{result['id']}  {caption}", level=1)
                picture(document, manifest.parent / filename)

    output = manifest.parent / "ui-evaluation.docx"
    document.save(output)
    print(f"Word report: {output}")


if __name__ == "__main__":
    create_report(Path(sys.argv[1]))
