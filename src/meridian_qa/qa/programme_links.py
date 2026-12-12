"""Join catalogue records to programme-specific handbook evidence."""
import re

from meridian_qa.qa.structured_facts import PLACEMENT_ROW, contains, source, unresolved

CODE = r"(?:BT|MT|PHD)-[A-Z]+(?:-[A-Z]+)*"
CATALOGUE = re.compile(rf"^Programme and code: (?P<name>.+?) (?P<code>{CODE})(?: \||$)")
DEGREES = {"BT": "B.Tech", "MT": "M.Tech", "PHD": "PhD"}
ALIASES = {
    "BT-CSE": ("CSE",), "BT-ECE": ("ECE",), "BT-EE": ("EE", "Electrical"),
    "BT-CE": ("Civil",), "BT-ME": ("Mechanical",), "BT-PE": ("Production",),
    "PHD-CSE": ("CSE",), "PHD-ECE": ("ECE",), "PHD-ME": ("Mechanical",), "PHD-IE": ("Industrial",),
    "MT-ME": ("Mechanical",), "MT-IE": ("Industrial",), "MT-SE": ("Structural",),
    "MT-CSP": ("signal processing",), "MT-EVLSI": ("VLSI",),
    "MT-CSE-IT": ("information technology",), "MT-CSE-CS": ("cyber security",),
}


def programme_codes(question, rows):
    explicit = tuple(dict.fromkeys(m[0].upper() for m in re.finditer(rf"\b{CODE}\b", question, re.I)))
    if explicit:
        return explicit
    catalogue = [match for row in rows
                 if (match := CATALOGUE.match(row["text"].partition("\n")[2]))]
    degree_matches = list(re.finditer(r"\b(?:B\.Tech|M\.Tech|PhD)\b", question, re.I))

    def candidates(text, prefix=None):
        return [match["code"] for match in catalogue
                if (not prefix or match["code"].split("-")[0] == prefix)
                and any(contains(text, name) for name in
                        (match["name"], *ALIASES.get(match["code"], ())))]

    if len(degree_matches) < 2:
        prefix = next((key for key, label in DEGREES.items() if degree_matches
                       and degree_matches[0][0].casefold() == label.casefold()), None)
        return tuple(dict.fromkeys(candidates(question, prefix)))

    codes = []
    for i, match in enumerate(degree_matches):
        prefix = next(key for key, label in DEGREES.items() if label.casefold() == match[0].casefold())
        end = degree_matches[i + 1].start() if i + 1 < len(degree_matches) else len(question)
        scoped = candidates(question[match.end():end], prefix)
        if not scoped:
            # The final branch may apply to both degrees, as in B.Tech and PhD ECE.
            shared = candidates(question, prefix)
            if len(shared) != 1:
                return ()
            scoped = shared
        codes.extend(scoped)
    return tuple(dict.fromkeys(codes))



def programme_records(rows, code):
    """Yield explicitly scoped links, distinguishing catalogue, tuition and outcomes."""
    for row in rows:
        heading, _, quote = row["text"].partition("\n")
        if row["file"].startswith("Meridian_Vale_Admissions_"):
            if (match := CATALOGUE.match(quote)) and match["code"] == code:
                yield "admissions", row, quote
            elif re.search(rf"\| Code: {re.escape(code)} \|", quote):
                yield "tuition", row, quote
        elif row["file"].startswith("Meridian_Vale_Internships_"):
            if (match := PLACEMENT_ROW.fullmatch(quote)) and match["code"] == code:
                yield "outcomes", row, quote
        elif row["file"].startswith("Meridian_Vale_Programmes_") and heading.endswith(" / " + code):
            yield "curriculum", row, quote
        elif row["file"].startswith("Meridian_Vale_College_Identity_"):
            if quote.startswith("Programmes: ") and contains(quote.partition(". Department office")[0], code):
                yield "department", row, row["text"].split(" / ")[-1]


def programme_fact(part, context, rows):
    """Answer bounded catalogue, tuition, curriculum and placement requests from their keyed rows."""
    if re.search(r"\b(?:refund\w*|scholarships?|grants?|hostel|housing|waiver|highest|average|maximum)\b", part, re.I):
        return None
    kind = None
    if re.search(r"\b(?:placement (?:rates?|percentages?|outcomes)|median CTC)\b", part, re.I):
        kind = "outcomes"
    elif re.search(r"\btuition\b", part, re.I):
        kind = "tuition"
    elif re.search(r"\b(?:seats?|intake|academic focus)\b", part, re.I):
        kind = "admissions"
    elif re.search(r"\b(?:which|what) department\b|\bdepartment head\b(?:.*\bfor\b)?", part, re.I):
        kind = "department"
    elif re.search(r"\b(?:courses?|subjects?|credits?|curriculum)\b", part, re.I) and re.search(r"\bsemester\s+\d+\b", part, re.I):
        kind = "curriculum"
    if not kind:
        return None
    if kind == "tuition" and not re.search(r"\b(?:semester|year|annual|two semesters)\b", part, re.I):
        return None
    codes = programme_codes(part, rows) or programme_codes(context, rows)
    if not codes:
        return None
    comparing = re.search(r"\b(?:compar\w*|versus|vs\.?|both)\b", part, re.I)
    if len(codes) > 1 and not comparing:
        return None
    years = tuple(dict.fromkeys(re.findall(r"\b20\d{2}\b", part) or re.findall(r"\b20\d{2}\b", context)))
    if kind == "outcomes" and (not years or (len(years) > 1 and not comparing)):
        return None
    # Explicit paired comparisons must not become a Cartesian product.
    if kind == "outcomes" and len(codes) > 1 and len(years) > 1:
        return unresolved("clarify", "Which graduating year should I use for each programme, or should I show both years for both?")
    semester = re.search(r"\bsemester\s+(\d+)\b", part, re.I)
    lines, sources, missing = [], [], []
    for code in codes:
        for year in years if kind == "outcomes" else (None,):
            records = [(row, quote) for topic, row, quote in programme_records(rows, code)
                       if topic == kind
                       and (kind != "tuition" or not years or
                            any(row["academic_year"] and row["academic_year"].startswith(year) for year in years))
                       and (not year or row["section"].endswith(f"Class of {year}"))
                       and (kind != "curriculum" or quote.startswith(f"Semester: {semester[1]} |"))]
            label = f"{code}, class of {year}" if year else code
            if len(records) != 1:
                missing.append(label)
                continue
            row, quote = records[0]
            if kind == "outcomes":
                placement = PLACEMENT_ROW.fullmatch(quote)
                if re.search(r"\bmedian CTC\b", part, re.I):
                    median = placement["median"]
                    value = f"Median CTC: INR {median} LPA." if median not in ("–", "—", "-") else "Median CTC was not reported."
                    if re.search(r"\bplacement (?:rates?|percentages?|outcomes)\b", part, re.I):
                        value += f" {placement['placed']} of {placement['eligible']} eligible seekers placed ({placement['rate']})."
                else:
                    value = f"{placement['placed']} of {placement['eligible']} eligible seekers placed ({placement['rate']})."
            else:
                value = quote
            sources.append(source(row, quote))
            lines.append(f"**{label}** · {value} [{len(sources)}]")
    if missing:
        lines.append("I couldn’t verify a unique handbook record for " + ", ".join(missing) + ".")
    return {"status": ("partial" if sources else "missing") if missing else "answer",
            "reply": "\n\n".join(lines), "sources": sources}
