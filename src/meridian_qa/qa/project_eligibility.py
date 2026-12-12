"""Match student profiles to active research opportunities in the handbook."""
import re

from meridian_qa.qa.relationships import PROJECT, PROJECT_ID, project_relationship_fact, scope
from meridian_qa.qa.structured_facts import cited, contains, source, unresolved

YEAR_NAMES = {"first": 1, "second": 2, "third": 3, "fourth": 4}
YEAR = re.compile(r"\b(first|second|third|fourth|[1-4](?:st|nd|rd|th)?)\s*[- ]?year\b", re.I)
DEGREE = re.compile(r"B\.Tech|M\.Tech|PhD", re.I)
CODE = re.compile(r"\b(?:BT|MT|PHD)-[A-Z]+(?:-[A-Z]+)*\b", re.I)
SEAT = r"(?:one|two|three|\d+)"
ROLE = re.compile(rf"^{SEAT} (?P<programme>.*?) (?:testers?|volunteers?|students?)$", re.I)
ROLE_SPLIT = re.compile(rf"\s+(?:and|or)\s+(?={SEAT}\s)", re.I)
PARTICIPATION = re.compile(r"^How to participate: (.+?)\. (.+?) required\.$", re.I)

BRANCH_CODES = {"cse": "BT-CSE", "ece": "BT-ECE", "ee": "BT-EE", "electrical": "BT-EE",
                "civil": "BT-CE", "mechanical": "BT-ME", "production": "BT-PE"}
MASTERS_CODES = {"signal processing": "MT-CSP", "communication and signal processing": "MT-CSP",
                 "vlsi": "MT-EVLSI", "structural": "MT-SE", "mechanical": "MT-ME",
                 "industrial": "MT-IE", "information technology": "MT-CSE-IT",
                 "cyber security": "MT-CSE-CS"}
DEGREE_CODES = {"BT": "b.tech", "MT": "m.tech", "PHD": "phd"}


def year_number(value):
    return YEAR_NAMES[value] if value in YEAR_NAMES else int(value[0])


def student_profile(question):
    code_match = CODE.search(question)
    degree_match = DEGREE.search(question)
    code = code_match[0].upper() if code_match else None
    degree = DEGREE_CODES[code.split("-")[0]] if code else (
        degree_match[0].casefold() if degree_match else None)
    if degree in ("b.tech", "m.tech") and not code:
        aliases = BRANCH_CODES if degree == "b.tech" else MASTERS_CODES
        branches = {branch_code for branch, branch_code in aliases.items()
                    if contains(question, branch)}
        if len(branches) == 1:
            code = branches.pop()
    year = YEAR.search(question)
    return degree, code, year_number(year[1].lower()) if year else None


def requirement(role):
    match = ROLE.fullmatch(role)
    if not match:
        return None
    programme = match["programme"].casefold()
    year = YEAR.search(programme)
    if year:
        prefix, suffix = programme[:year.start()], programme[year.end():]
        if not suffix.startswith("-or-above"):
            return None
        programme = (prefix + suffix.removeprefix("-or-above")).strip()
    minimum = year_number(year[1].lower()) if year else None
    if programme in DEGREE_CODES.values():
        return programme, (), minimum
    if CODE.fullmatch(programme):
        code = programme.upper()
        return DEGREE_CODES[code.split("-")[0]], (code,), minimum
    if programme.startswith("b.tech "):
        branches = programme.removeprefix("b.tech ").split(" or ")
        if all(branch in BRANCH_CODES for branch in branches):
            return "b.tech", tuple(BRANCH_CODES[branch] for branch in branches), minimum
    if programme == "m.tech research":
        return "m.tech", (), minimum
    return None


def active_rules(rows):
    projects, rules = {}, {}
    for row in rows:
        if row["subsection"] != "Current project" or not row["file"].startswith("Meridian_Vale_Faculty_"):
            continue
        quote = row["text"].partition("\n")[2]
        if match := PROJECT.match(quote):
            projects.setdefault(scope(row), []).append((match, row, quote))
        elif quote.startswith("How to participate:"):
            rules.setdefault(scope(row), []).append((row, quote))
    for key, entries in projects.items():
        participation = rules.get(key, [])
        if len(entries) != 1 or len(participation) != 1:
            yield entries, None
            continue
        rule, quote = participation[0]
        parsed = PARTICIPATION.fullmatch(quote)
        if not parsed:
            yield entries, None
            continue
        roles = [requirement(role) for role in ROLE_SPLIT.split(parsed[1])]
        skills = [skill.strip() for skill in re.split(r"\s+and\s+", parsed[2], flags=re.I)]
        yield entries, (roles, skills, rule, quote) if all(roles) else None


def project_eligibility_fact(question, rows):
    """Enumerate all current handbook opportunities matching a student profile."""
    if not ((re.search(r"\bprojects?\b", question, re.I) or PROJECT_ID.search(question))
            and re.search(r"\b(?:apply|join|eligib\w*|participate|open to)\b", question, re.I)
            and re.search(r"\b(?:which|what|list|am i|can i)\b", question, re.I)):
        return None
    degree, code, year = student_profile(question)
    opportunities = list(active_rules(rows))
    named = set()
    active_ids = set()
    for entries, _ in opportunities:
        for project, _, _ in entries:
            active_ids.add(project["id"])
            if contains(question, project["name"]):
                named.add(project["id"])
    explicit = {match[0].upper() for match in PROJECT_ID.finditer(question)}
    requested = named | explicit
    completed = []
    for row in rows:
        if row["subsection"] != "Completed project" or not row["file"].startswith("Meridian_Vale_Faculty_"):
            continue
        quote = row["text"].partition("\n")[2]
        if (project := PROJECT.match(quote)) and (project["id"] in explicit or contains(question, project["name"])):
            completed.append((project, row, quote))
    if len(completed) == 1 and not (requested & active_ids):
        project, row, quote = completed[0]
        if not explicit or explicit == {project["id"]}:
            return cited(f"**{project['name']} ({project['id']})** is listed as completed. "
                         "The handbook does not list it as an active opportunity.", row, quote)
    # Keep third-person questions without a complete profile on the existing route.
    if not degree and not re.search(r"\b(?:i|my|me)\b", question, re.I):
        return None
    if not degree:
        return unresolved("clarify", "What degree and programme are you in, and what year are you studying?")
    if re.search(r"\b(?:completed|past|inactive)\b", question, re.I):
        return None

    replies, sources, rejected = [], [], []
    unverified = sorted(requested - active_ids)
    for entries, rule in opportunities:
        if requested and not any(project["id"] in requested for project, _, _ in entries):
            continue
        if rule is None:
            unverified.extend(project["id"] for project, _, _ in entries)
            continue
        project, row, project_quote = entries[0]
        roles, skills, eligibility_row, eligibility_quote = rule
        matched = []
        for required_degree, codes, minimum in roles:
            if degree == required_degree and (not codes or not code or code in codes):
                if minimum is None or year is None or year >= minimum:
                    pending = []
                    if codes and not code:
                        pending.append("programme (" + " or ".join(codes) + ")")
                    if minimum is not None and year is None:
                        pending.append(f"year of study (year {minimum} or above)")
                    matched.append(pending)
        if not matched:
            rejected.append(source(eligibility_row, eligibility_quote))
            continue
        project_ref = len(sources) + 1
        eligibility_ref = project_ref + 1
        sources.extend((source(row, project_quote), source(eligibility_row, eligibility_quote)))
        # Skill names appearing in a question can be requested subject matter, so
        # only treat a skill as stated when it follows a first-person skill cue.
        skill_statement = re.search(
            r"\b(?:i (?:know|have|learned|can use)|who knows?|with experience (?:in|using)|who (?:has|have) experience (?:in|using))\s+([^?.;]+)",
            question, re.I,
        )
        stated = skill_statement[1] if skill_statement else ""
        confirmed_skills = re.split(r"\b(?:but|without|no|not)\b", stated, maxsplit=1)[0]
        missing_skills = [skill for skill in skills if not contains(confirmed_skills, skill)]
        pending = min(matched, key=len) + missing_skills
        label = "Still to confirm: " + ", ".join(pending) + "." if pending else "Matches the programme, year, and skills you stated."
        relation = project_relationship_fact(
            f"Who leads {project['id']}, which lab supports it, and who is the lab contact?",
            "", rows,
        )
        detail = ""
        if relation and relation["sources"]:
            refs = {}
            for number, citation in enumerate(relation["sources"], 1):
                if citation not in sources:
                    sources.append(citation)
                refs[number] = sources.index(citation) + 1
            detail = "\n" + re.sub(r"\[(\d+)\]", lambda m: f"[{refs[int(m[1])]}]", relation["reply"])
        replies.append(f"### {project['name']} ({project['id']}) [{project_ref}]\n"
                       f"{eligibility_quote.removeprefix('How to participate: ')} [{eligibility_ref}]\n"
                       f"{label}{detail}")
    if not replies:
        if unverified:
            return unresolved("missing", "I couldn’t verify the participation rules for " + ", ".join(unverified) + ".")
        if requested and not rejected:
            return unresolved("missing", "I couldn’t verify an active handbook opportunity for the requested project.")
        refs = " ".join(f"[{n}]" for n in range(1, len(rejected) + 1))
        return {"status": "answer", "reply": "The published active-project listings show no match for "
                f"the programme and year you gave. {refs}".strip(), "sources": rejected}
    if unverified:
        replies.append("I couldn’t verify the participation rules for " + ", ".join(unverified) + ".")
    return {"status": "partial" if unverified else "answer",
            "reply": "\n\n".join(replies), "sources": sources}
