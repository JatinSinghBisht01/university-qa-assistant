"""Resolve awards, societies and shuttle routes through their published IDs."""
import re

from meridian_qa.qa.structured_facts import contains, source

DIRECTORY = re.compile(r"^((?:MV-(?:UG|PG)-[A-Z]+|MV-DRF|SOC-[A-Z]+|TR-[A-Z]\d+))\s*[|·]\s*(.+)$")
ALIASES = {"MV-UG-ACCESS": "Access Grant", "MV-UG-MERIT": "Entry Merit Scholarship",
           "MV-PG-GATE": "GATE Tuition Scholarship", "SOC-ROB": "robotics society"}


def directory_fact(part, context, rows):
    """Return the requested records for a uniquely identified named entity."""
    entries = {}
    for row in rows:
        match = DIRECTORY.fullmatch(row["subsection"])
        if match and row["file"].startswith(("Meridian_Vale_Campus_", "Meridian_Vale_Admissions_")):
            entries.setdefault((match[1], match[2]), []).append(row)
    matches = []
    for query in (part, context):
        matches = [(code, name, records) for (code, name), records in entries.items()
                   if any(contains(re.sub(r"\bscholarships\b", "scholarship", query, flags=re.I), alias) for alias in (code, name, ALIASES.get(code, name)))]
        if matches:
            break
    if len(matches) != 1:
        return None
    code, name, records = matches[0]
    # These lookups expose policy text. Personal eligibility, prices and
    # predictions still use the existing context-aware question workflow.
    if re.search(r"\b(?:do i qualify|am i eligible|first[- ]year|how much.*fare|exact fare)\b", part, re.I):
        return None
    if code.startswith("MV-"):
        if re.search(r"\b(?:renew\w*|renewal)\b", part, re.I):
            selected = [row for row in records if "\nRenewal." in row["text"]]
            selected.extend(row for row in rows if row["section"] == "12. Applying for and renewing aid"
                            and "\nSubmit the annual renewal form" in row["text"])
        elif re.search(r"\b(?:requirements?|criteria|eligibility|award|cover\w*)\b", part, re.I):
            selected = [row for row in records if "\nEligibility and award." in row["text"]]
            if "household income" in part.casefold():
                return None  # Preserve the narrower grant-income answer path.
        else:
            return None
    elif code.startswith("SOC-"):
        if re.search(r"\b(?:lead\w*|contact|email)\b", part, re.I):
            selected = [row for row in records if "\nStudent lead:" in row["text"]]
        elif re.search(r"\b(?:activities|joining|join|registration)\b", part, re.I):
            selected = [row for row in records if "\nActivities:" in row["text"]]
            if re.search(r"\b(?:join\w*|registration)\b", part, re.I) and any(
                "general registration" in row["text"].casefold() for row in selected
            ):
                selected.extend(row for row in rows if row["section"] == "1. Getting involved on campus"
                                and "open Campus Life, select the society code" in row["text"])
        else:
            return None
    else:
        if re.search(r"\b(?:stops?|depart\w*|times?|schedule|timetable)\b", part, re.I):
            selected = records
        elif re.search(r"\b(?:desk|contact|email)\b", part, re.I):
            selected = [row for row in rows if row["section"] == "4. Campus transport"
                        and "\nTransport Desk:" in row["text"]]
        else:
            return None
    if not selected:
        return None
    citations = [source(row, row["text"].partition("\n")[2]) for row in selected]
    answer = "\n\n".join(f"{item['quote']} [{i}]" for i, item in enumerate(citations, 1))
    return {"status": "answer", "reply": f"**{name} ({code})**\n\n{answer}", "sources": citations}
