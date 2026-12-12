"""Signals that guide handbook selection and placement-cohort clarification."""
import re

TOPICS = {
    "Admissions": r"admission|appl(?:y|ication)|eligib(?:le|ility)|tuition|fees?|scholarship|fellowship|refund|stipend|cost|GATE|JEE",
    "Programmes": r"semester|curriculum|credits?|grading|attendance|revaluation|supplementary|exams?|subjects?|dissertation",
    "Faculty": r"faculty|professors?|research projects?|projects?|labs?|supervisors?",
    "Internships": r"internships?|placements?|placed|salary|CTC|PPO|recruitment",
    "Campus": r"hostels?|housing|societ(?:y|ies)|clubs?|counselling|accessibility|transport|shuttle|grievances?",
    "College_Identity": r"director|deans?|leadership|department head|head of|mission|vision|conduct|integrity",
}


def handbooks(query):
    return {name for name, terms in TOPICS.items()
            if re.search(r"\b(?:" + terms + r")\b", query, re.I)}


def fee_clarification(part, context):
    """Ask for missing programme and cost scope on underspecified study-cost requests."""
    if (not re.search(r"\b(?:cost|fees?|tuition|how much .{0,35}pay)\b", part, re.I)
            or re.search(r"\b(?:scholarships?|grants?|fellowships?|refund\w*|withdraw\w*)\b", context, re.I)
            or re.search(r"\b(?:application|deposit|mess only|late fee|hostel fees|room fees|room costs?|shuttle|pass|fare)\b", part, re.I)):
        return None
    scope = part if re.search(r"\b(?:B\.Tech|M\.Tech|PhD|(?:BT|MT|PHD)-[A-Z]+)\b", part, re.I) else context
    missing = []
    degree = re.search(r"\b(?:B\.Tech|M\.Tech|PhD)\b", scope, re.I)
    branch = re.search(r"\b(?:CSE|ECE|civil|mechanical|electrical|production|industrial|structural|"
                       r"VLSI|information technology|cyber security|signal processing)\b", scope, re.I)
    if not re.search(r"\b(?:BT|MT|PHD)-[A-Z]+\b", scope, re.I):
        if not degree and branch:
            missing.append("which degree you mean")
        elif not branch:
            missing.append("which branch or specialization you mean" if degree else
                           "which degree and branch or specialization you mean")
    if not re.search(r"\b(?:tuition|hostel|housing|commut(?:er|ing)|day scholar)\b", part, re.I):
        missing.append("whether you want tuition alone or the total including housing")
    if not re.search(r"\b(?:(?:first|second|third|fourth|\d+)[ -]year|semester|annual(?:ly)?|per year|entire programme)\b", part, re.I):
        missing.append("which semester or year to price")
    if missing:
        return "Could you tell me " + (", ".join(missing[:-1]) + (", and " if len(missing) > 2 else " and ") if len(missing) > 1 else "") + missing[-1] + "?"
    return None


def clarification(query):
    if not re.search(r"\b(placement rate|placement percentage|placed|median CTC)\b", query, re.I):
        return None
    if (re.search(r"\bECE\b", query, re.I)
            and not re.search(r"\b(B\.Tech|M\.Tech|PhD|BT-ECE|PHD-ECE|undergraduate|doctoral|both|all degrees|compare)\b", query, re.I)):
        return "Do you mean B.Tech ECE or PhD ECE? Their placement outcomes are reported separately."
    return None
