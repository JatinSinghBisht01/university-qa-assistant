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
        r"how many .{0,95}placed|median (?:CTC|salary)|(?:highest|average|maximum) (?:[^?,]{1,55} )?(?:salary|CTC)|"
        r"(?:number|count) of .{0,45}placed|how many .{0,45}(?:eligible seekers|placement seekers))\b",
        part, re.I,
    ):
        return None
    if re.search(r"\b(?:highest|average|maximum) (?:[^?,]{1,55} )?(?:salary|CTC)\b", part, re.I):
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
    overall = re.search(r"\b(?:overall|university-wide|all[ -]programmes|across all (?:degrees|programmes))\b", part, re.I)
    if overall and not re.search(r"\bmedian\b", part, re.I):
        if len(years) != 1:
            return unresolved("clarify", "Which graduating year should I use for the overall placement rate?")
        year = next(iter(years))
        for row in rows:
            if (row["file"].startswith("Meridian_Vale_Internships_")
                    and row["section"].endswith(f"Class of {year}")):
                quote = row["text"].partition("\n")[2]
                if quote.startswith("All programmes:"):
                    return cited(f"**Class of {year}, all programmes.** {quote}", row, quote)
        return unresolved("missing", f"I couldn’t verify an overall placement rate for {year}.")
    if len(years) != 1:
        if len({item[3]["code"] for item in candidates}) == 1:
            return unresolved("clarify", "Which graduating year should I use for the placement figures?")
        return unresolved("clarify", "Which graduating year should I use, and do you want a "
                          "specific programme or the rate across all programmes?")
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


def attendance_fact(part, rows):
    """Read the threshold and exception together for numeric attendance questions."""
    if not (re.search(r"\battendance\b", part, re.I) and
            re.search(r"\b(?:exam\w*|sit|eligible|condonation)\b", part, re.I)):
        return None
    values = re.findall(r"(\d+(?:\.\d+)?)\s*%", part)
    if len(values) != 1 or not 0 <= float(values[0]) <= 100:
        return None
    attendance = float(values[0])
    for row in rows:
        if not (row["file"].startswith("Meridian_Vale_Programmes_") and
                row["subsection"].endswith("Attendance and exam eligibility")):
            continue
        quote = row["text"].partition("\n")[2]
        minimum = re.search(r"need at least (\d+)% attendance", quote)
        exception = re.search(r"A student at (\d+)% to below (\d+)% may apply for condonation (.+?\.) "
                              r"(The Dean \(Academic\) decides before the exam\.)", quote)
        if not minimum or not exception or minimum[1] != exception[2]:
            continue
        threshold, lower = int(minimum[1]), int(exception[1])
        if attendance >= threshold:
            reply = f"At **{attendance:g}%**, you meet the {threshold}% attendance requirement for the course."
        elif attendance >= lower:
            reply = (f"At **{attendance:g}%**, you can sit the exam if the Dean (Academic) approves condonation. "
                     f"Apply {exception[3]} {exception[4]}")
        else:
            reply = (f"At **{attendance:g}%**, you fall below the {lower}% lower limit for condonation "
                     f"and do not meet the {threshold}% exam attendance requirement.")
        return cited(reply, row, quote)
    return None


def admissions_fact(part, rows):
    """Read scoped calendar dates and published cost examples from the index."""
    if re.search(r"\b(?:application deadline|applications? close|last date to apply)\b", part, re.I):
        degrees = [degree for degree in ("B.Tech", "M.Tech", "PhD") if contains(part, degree)]
        if len(degrees) != 1:
            return None
        degree = degrees[0]
        calendar = [row for row in rows if row["section"] == "1. Admissions calendar"]
        row = next((row for row in calendar if "\nMilestone: Application deadline" in row["text"]), None)
        timing = next((row for row in calendar if "Application windows close at" in row["text"]), None)
        if row and timing:
            day = re.search(re.escape(degree) + r": ([^|]+)", row["text"])
            year = re.search(r"All dates are in (20\d{2})", timing["text"])
            hour = re.search(r"close at (.+?) on the listed deadline", timing["text"])
            if day and year and hour:
                requested = re.findall(r"\b20\d{2}\b", part)
                if requested and set(requested) != {year[1]}:
                    return unresolved("missing", "I couldn’t verify an application deadline for that year.")
                return {"status": "answer",
                        "reply": f"{degree} applications close on **{day[1].strip()} {year[1]}** at {hour[1]}. [1] [2]",
                        "sources": [source(item, item["text"].partition("\n")[2]) for item in (row, timing)]}

    if (re.search(r"\bfirst[- ]year\b", part, re.I)
            and re.search(r"\b(?:cost|fees?)\b", part, re.I)
            and contains(part, "B.Tech") and contains(part, "ECE")
            and re.search(r"\btwin[- ]sharing\b", part, re.I)
            and not re.search(r"\b(?:after (?:aid|waivers?|scholarships?|discounts?)|excluding (?:deposits|mess|tuition))\b", part, re.I)):
        examples = [row for row in rows if row["subsection"] == "Example first-year amounts"]
        example = next((row for row in examples if "\nB.Tech ECE with a twin-sharing room" in row["text"]), None)
        exclusion = next((row for row in examples if "Both examples exclude the separate application fee." in row["text"]), None)
        if example and exclusion:
            quote = example["text"].partition("\n")[2]
            return {"status": "answer", "reply": f"{quote} [1] The application fee is separate. [2]",
                    "sources": [source(example, quote),
                                source(exclusion, "Both examples exclude the separate application fee.")]}
    return None


def curriculum_fact(part, query, rows):
    """Find a named lab in the requested programme and read its semester and credits."""
    if not (re.search(r"\b(?:semester|credits?)\b", part, re.I) and re.search(r"\blab\b", query, re.I)):
        return None
    if not (contains(query, "BT-ECE") or (contains(query, "B.Tech") and contains(query, "ECE"))):
        return None
    matches = []
    for row in rows:
        if not (row["file"].startswith("Meridian_Vale_Programmes_") and row["kind"] == "table_row"):
            continue
        heading, _, quote = row["text"].partition("\n")
        if not heading.endswith("/ BT-ECE"):
            continue
        semester = re.match(r"Semester: (\d+) \|", quote)
        for lab, credits in re.findall(r"([^;|:]+? Lab) \((\d+)\)", quote):
            if semester and contains(query, lab.strip()):
                matches.append((row, quote, semester[1], lab.strip(), credits))
    if len(matches) == 1:
        row, quote, semester, lab, credits = matches[0]
        return cited(f"{lab} is in **semester {semester}** and carries **{credits} credits**.", row, quote)
    return None
