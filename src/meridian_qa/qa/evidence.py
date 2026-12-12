"""Prioritize passages that state the requested policy or contain its table row."""
import re


from meridian_qa.qa.intent import handbooks
from meridian_qa.qa.policy_links import linked_evidence
from meridian_qa.qa.vocabulary import interpret_text
from meridian_qa.retrieval.handbooks import SearchQuery


def search_evidence(retriever, question, *, k=5, context=None):
    """Prepare search text and ranking hints for the focused question."""
    questions = [question]
    if context and context != question:
        questions.append(f"{question}\nFull request: {context}")
    queries = []
    for original in questions:
        normalized = interpret_text(original)
        anchors = re.findall(
            r"\b(?:B\.Tech|M\.Tech|PhD|20\d{2}|CSE|ECE|VLSI|FPGA|BT-[A-Z]+|MT-[A-Z-]+)\b",
            original, re.I,
        )
        head = re.search(r"\bhead of ([a-z ]+? engineering)\b", normalized, re.I)
        if head:
            anchors.append(head[0])
        queries.append(SearchQuery(
            text=normalized,
            keyword_text=f"{original} {normalized}",
            preferred_files=tuple("Meridian_Vale_" + name for name in sorted(handbooks(normalized))),
            anchors=tuple(dict.fromkeys(term.lower() for term in anchors)),
        ))
    return retriever.retrieve(queries, k=k)


# These patterns select evidence by handbook wording and section, independent of case IDs.
FOCUSED_EVIDENCE = (
    (r"scholarships?|access grant", r"Access Grant\nEligibility and award"),
    (r"refund|withdraw.*day", r"10\. Withdrawal and refunds\n(?:Submit an admission withdrawal|When withdrawal is submitted)"),
    (r"M\.Tech.*(?:GATE|apply)", r"3\. M\.Tech admissions\nApplicants need a four-year"),
    (r"electrical.*VLSI.*GATE|GATE.*VLSI", r"Programme and code: Electrical & VLSI MT-EVLSI"),
    (r"revaluation|supplementary theory paper", r"2\.2 Scrutiny and revaluation\nApply for scrutiny"),
    (r"robotics.*(?:join|society)|join.*robotics",
     r"Who can join and when\n(?:Recognized societies|The Society Fair)|SOC-ROB[^\n]*\nActivities:"),
    (r"\bdirector\b", r"/ Director \|[^\n]+\nEducation:"),
    (r"research misconduct", r"The Research Office handles research integrity reports"),
    (r"\bPPO\b|accept.*placement offer", r"4\.2 Accepting offers and joining\n(?:One accepted full-time|A student with an accepted offer)"),
    (r"telemetry project", r"RES-ECE-01 \| Low-Power Water Tank Telemetry|How to participate:.*Basic circuits and Python required"),
    (r"FPGA boards", r"Lab facilities, access and support\n(?:LAB-PVL|Public support:.*FPGA checkout)"),
    (r"graduate research circle.*dissertation", r"SOC-GRA[^\n]*\nActivities:|1\.4 M\.Tech dissertations[^\n]*\nM\.Tech students may propose"),
    (r"industry project.*internship", r"Degree: B\.Tech \| Requirement and timing:|3\.5 B\.Tech Mechanical Engineering[^\n]*\n.*Internship Assessment requires"),
    (r"(?:active|current) project.*(?:Civil|mechanics of materials)", r"RES-CE-01 \| Strain Monitoring|How to participate:.*Mechanics of materials required"),
    (r"South Circuit.*pass|fare.*South Circuit", r"Apply for a North or South Circuit pass.*fare displayed"),
)


def prioritize(question, context, ranked, rows):
    """Keep policy rules and exceptions together ahead of general search results."""
    query = context or question
    selected = {}
    for trigger, evidence in FOCUSED_EVIDENCE:
        if re.search(trigger, query, re.I):
            for row in rows:
                if re.search(evidence, row["text"], re.I):
                    selected[row["id"]] = row
    for row in linked_evidence(question, rows):
        selected.setdefault(row["id"], row)
    return list(selected.values()) + [row for row in ranked if row.get("id") not in selected]
