"""Resolve placement figures and department heads from authoritative index records."""
import re

DEGREES = {"b.tech": "BT", "m.tech": "MT", "phd": "PHD"}
PLACEMENT_ROW = re.compile(
    r"Branch or specialization: (?P<branch>.+?) \((?P<code>[A-Z-]+)\)"
    r" \| Eligible seekers: (?P<eligible>[\d,]+) \| Placed: (?P<placed>[\d,]+)"
    r" \| Rate: (?P<rate>[^|]+?) \| Median CTC \(LPA\): (?P<median>.+)"
)
HEAD = re.compile(r" / Head of (?P<department>.+?) \| (?P<name>[^\n]+)\n")
BRANCH_ALIASES = {"CSE – IT": ("information technology",),
                  "Electrical & VLSI": ("VLSI",),
                  "Communication & Signal Processing": ("signal processing",)}


def contains(text, label):
    return re.search(r"(?<![\w-])" + re.escape(label) + r"(?![\w-])", text, re.I)


def source(passage, quote):
    return {key: passage[key] for key in ("file", "page", "section")} | {"quote": quote}


def cited(reply, passage, quote):
    return {"status": "answer", "reply": reply + " [1]", "sources": [source(passage, quote)]}


def unresolved(status, reply):
    return {"status": status, "reply": reply, "sources": []}


def placement_fact(part, query, rows):
    """Use the clause for the metric and the full question for shared cohort details."""
    if not re.search(
        r"\b(?:placement rate|placement percentage|percent(?:age)? .{0,65}placed|"
        r"how many .{0,95}placed|median (?:CTC|salary)|(?:highest|average|maximum) (?:[^?.,]{1,55} )?(?:salary|CTC)|"
        r"(?:number|count) of .{0,45}placed|how many .{0,45}(?:eligible seekers|placement seekers))\b",
        part, re.I,
    ):
        return None
    if re.search(r"\b(?:highest|average|maximum) (?:[^?.,]{1,55} )?(?:salary|CTC)\b", part, re.I):
        return unresolved("missing", "The published placement tables give median CTC. "
                          "I couldn’t verify the requested salary statistic.")
    years = set(re.findall(r"\b20\d{2}\b", part) or re.findall(r"\b20\d{2}\b", query))
    degrees = {code for label, code in DEGREES.items() if contains(part, label)}
    if not degrees:
        degrees = {code for label, code in DEGREES.items() if contains(query, label)}
    codes = set(re.findall(r"\b(?:BT|MT|PHD)-[A-Z]+(?:-[A-Z]+)*\b", part, re.I)
                or re.findall(r"\b(?:BT|MT|PHD)-[A-Z]+(?:-[A-Z]+)*\b", query, re.I))
    codes = {code.upper() for code in codes}
    candidates = []
    for row in rows:
        if not row["file"].startswith("Meridian_Vale_Internships_") or row["kind"] != "table_row":
            continue
        year = re.search(r"Class of (20\d{2})", row["section"])
        quote = row["text"].partition("\n")[2]
        match = PLACEMENT_ROW.fullmatch(quote)
        if not (year and match):
            continue
        code = match["code"]
        branch = match["branch"]
        aliases = (branch, *BRANCH_ALIASES.get(branch, ()))
        if ((codes and code not in codes) or (degrees and code.split("-")[0] not in degrees)
                or (not codes and not any(contains(query, alias) for alias in aliases))):
            continue
        candidates.append((year[1], row, quote, match))
    if len(years) != 1:
        return unresolved("clarify", "Which graduating year should I use for the placement figures?")
    selected = [item for item in candidates if item[0] in years]
    if len(selected) != 1:
        if len(selected) > 1:
            options = " or ".join(item[3]["code"] for item in selected)
            return unresolved("clarify", f"Which programme do you mean, {options}?")
        if candidates and not selected:
            return unresolved("missing", "I couldn’t verify a placement row for that programme and graduating year.")
        return unresolved("clarify", "Which degree and branch or specialization should I use for the placement figures?")
    year, row, quote, match = selected[0]
    label = f"{match['code']}, graduating class of {year}"
    if re.search(r"\bmedian\b", part, re.I):
        if match["median"] == "–":
            return unresolved("missing", f"The table does not publish a median CTC for {label}.")
        reply = f"For **{label}**, the median CTC was INR {match['median']} LPA."
    else:
        reply = (f"For **{label}**, {match['placed']} of {match['eligible']} eligible placement "
                 f"seekers were placed ({match['rate']}).")
    return cited(reply, row, quote)


def department_head_fact(part, rows):
    if not re.search(r"\bwho\b.{0,55}\b(?:heads|head of|department head)\b", part, re.I):
        return None
    matches = {}
    for row in rows:
        if not row["file"].startswith("Meridian_Vale_College_Identity_"):
            continue
        match = HEAD.search(row["text"])
        if match and (contains(part, match["department"])
                      or contains(part, match["department"].split(" and ")[0].split(" Engineering")[0])):
            matches[match["department"]] = (match, row)
    if len(matches) != 1:
        return unresolved("clarify", "Which department head are you asking about?")
    match, row = next(iter(matches.values()))
    return cited(f"**{match['name']}** is the Head of {match['department']}.",
                 row, match[0].removeprefix(" / ").strip())
