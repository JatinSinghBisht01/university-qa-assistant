"""Find policy counterparts across the handbook sections that define them."""
from itertools import zip_longest
import re

from meridian_qa.qa.programme_links import DEGREES, programme_codes, programme_records

# Each selector names its owning handbook and heading. Section prefixes are
# intentional where the handbook adds a cohort or a subordinate heading.
LINKS = (
    (r"\b(?:application|apply|admission)\b.*\b(?:documents?|checklist)\b|\bdocuments?\b.*\b(?:application|admission)\b",
     (("Admissions_", "5. How to apply", ""), ("Admissions_", "6. Documents checklist", ""))),
    (r"\b(?:admission offer|offer acceptance|accept my offer)\b",
     (("Admissions_", "7. Offers and admissions help", ""), ("Admissions_", "1. Admissions calendar", "accept"))),
    (r"\b(?:scholarship|fellowship|access grant)\b.*\b(?:apply|application|renew\w*)\b|\b(?:apply|renew\w*)\b.*\b(?:scholarship|fellowship|access grant)\b",
     (("Admissions_", "12. Applying for and renewing aid", ""),)),
    (r"\b(?:hostel|residence|residential|housing|room)\b.*\b(?:fees?|cost|pay|refund|allot\w*|cancel\w*)\b"
     r"|\b(?:fees?|cost|pay|refund|cancel\w*)\b.*\b(?:hostel|housing|room)\b",
     (("Campus_", "3. Hostels", "After accepting admission|Housing office"),
      ("Admissions_", "9. Hostel", "Room type|Twin-sharing|Before|Housing|Hostel accommodation|Refundable"),
      ("Admissions_", "10. Withdrawal", "Cancel housing"))),
    (r"\b(?:shuttle|transport|circuit)\b.*\b(?:pass|fare|accessibility|contact)\b",
     (("Campus_", "4. Campus transport", "Transport Portal|Transport Desk:"),)),
    (r"\b(?:grievance|appeal|complaint)\b",
     (("Campus_", "6. Grievances", "case number|grievances@|working days"),
      ("College_Identity_", "8. Policy owners", "Student Affairs"))),
    (r"\b(?:accessibility|accommodations?)\b",
     (("Campus_", "5. Accessibility", "To request|15 working days"),
      ("College_Identity_", "8. Policy owners", "Accessibility Office"))),
    (r"\b(?:research misconduct|academic integrity)\b",
     (("College_Identity_", "7. Academic integrity", "Report|appeal"),
      ("College_Identity_", "8. Policy owners", "Research Office handles"))),
    (r"\b(?:internship|PPO|pre.placement offer)\b.*\b(?:eligib\w*|apply|offer|placement|dissertation)\b",
     (("Internships_", "1. Internship requirements", "Degree:"),
      ("Internships_", "2. Internship support", "Placement Portal|Internship Portal"),
      ("Internships_", "4. Placement code", "One accepted full-time|higher-opportunity drive"))),
    (r"\b(?:revaluation|scrutiny)\b",
     (("Programmes_", "2. Supplementary exams", "Apply for scrutiny|For revaluation"),
      ("Campus_", "6. Grievances", "Written exam marks and revaluation"))),
)


def linked_evidence(question, rows):
    """Collect bounded linked evidence without changing exact lookup eligibility."""
    keywords = (
        (r"\b(?:apply|admission|eligibility|GATE|seats?)\b", "admissions"),
        (r"\b(?:tuition|fees?)\b", "tuition"),
        (r"\b(?:department|faculty)\b", "department"),
        (r"\b(?:courses?|curriculum|credits?|semesters?)\b", "curriculum"),
        (r"\b(?:placement rate|placement outcomes|median CTC)\b", "outcomes"),
    )
    codes = programme_codes(question, rows)
    years = set(re.findall(r"\b20\d{2}\b", question))
    selected = {}
    if len(codes) == 1:
        for topic, row, _ in programme_records(rows, codes[0]):
            if not any(topic == key and re.search(pattern, question, re.I) for pattern, key in keywords):
                continue
            if topic == "outcomes" and years and not any(row["section"].endswith(f"Class of {year}") for year in years):
                continue
            if topic == "curriculum" and row["kind"] == "table_row":
                continue  # Ranked search or exact semester lookup handles the larger curriculum.
            selected[row["id"]] = row
    groups = []
    if len(codes) == 1:
        code = codes[0]
        degree = DEGREES[code.split("-")[0]]
        for section, terms in (
            ("1. Internship requirements", r"\binternships?\b"),
            ("3. Placement registration", r"\bplacement eligibility\b"),
        ):
            if re.search(terms, question, re.I):
                groups.append([row for row in rows if row["file"].startswith("Meridian_Vale_Internships_")
                               and row["section"].startswith(section)
                               and f"\nDegree: {degree} " in row["text"]])
        if re.search(r"\b(?:faculty|lecturers?|labs?|laborator(?:y|ies))\b", question, re.I):
            departments = {(row["file"], row["section"]) for row in rows
                           if row["file"].startswith("Meridian_Vale_Faculty_")
                           and "\nProgramme links:" in row["text"]
                           and re.search(rf"\b{re.escape(code)}(?![\w-])", row["text"])}
            groups.append([row for row in rows if (row["file"], row["section"]) in departments
                           and (re.search(r"\bfaculty\b", question, re.I) and row["subsection"] == "Faculty profiles"
                                or re.search(r"\b(?:labs?|laborator(?:y|ies))\b", question, re.I)
                                and row["subsection"] == "Lab facilities, access and support")])
    for trigger, links in LINKS:
        if not re.search(trigger, question, re.I):
            continue
        for handbook, section, wording in links:
            groups.append([row for row in rows
                           if row["file"].startswith("Meridian_Vale_" + handbook)
                           and row["section"].startswith(section)
                           and (not wording or re.search(wording, row["text"].partition("\n")[2], re.I))])
    for group in zip_longest(*groups):
        for row in group:
            if row is not None:
                selected.setdefault(row["id"], row)
    return list(selected.values())[:6]
