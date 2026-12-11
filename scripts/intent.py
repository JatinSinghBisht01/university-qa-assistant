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


def clarification(query):
    if not re.search(r"\b(placement rate|placement percentage|placed|median CTC)\b", query, re.I):
        return None
    if (re.search(r"\bECE\b", query, re.I)
            and not re.search(r"\b(B\.Tech|M\.Tech|PhD|BT-ECE|PHD-ECE|undergraduate|doctoral|both|all degrees|compare)\b", query, re.I)):
        return "Do you mean B.Tech ECE or PhD ECE? Their placement outcomes are reported separately."
    return None
