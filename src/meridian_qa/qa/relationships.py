"""Follow handbook links between projects, faculty, labs, and public support."""
import re

from meridian_qa.qa.structured_facts import contains, source

PROJECT = re.compile(
    r"^(?P<id>RES-[A-Z]+-\d+) \| (?P<name>.+?)\. Lead: (?P<lead>.+?)\. Dates: .+?\bLab: (?P<lab>LAB-[A-Z]+)\."
)
LAB = re.compile(r"^(?P<id>LAB-[A-Z]+) \| (?P<name>.+?)\. Facilities:")
FACULTY = re.compile(r"^(?P<id>FAC-[A-Z]+-\d+) \| (?P<name>.+?),")
PROJECT_ID = re.compile(r"\bRES-[A-Z]+-\d+\b", re.I)
LAB_ID = re.compile(r"\bLAB-[A-Z]+\b", re.I)
LAB_REQUEST = re.compile(
    r"\b(?:which|what)\s+(?:research\s+)?(?:labs?|laborator(?:y|ies))\b"
    r"|\b(?:name|identify|list)\s+the\s+(?:labs?|laborator(?:y|ies))\b"
    r"|\b(?:labs?|laborator(?:y|ies))\s+(?:for|supports?|hosts?)\b",
    re.I,
)
LEAD_REQUEST = re.compile(r"\b(?:who\s+(?:leads?|runs?|heads?|is\s+leading)|(?:project|research)\s+lead)\b", re.I)
CONTACT_REQUEST = re.compile(r"\b(?:contact|e-?mail|contact details?|lab assistant|lab contact|public support)\b", re.I)


def scope(row):
    return tuple(row[key] for key in ("file", "page", "section", "subsection"))


def person_key(name):
    return " ".join(re.sub(r"^(?:dr|prof|professor)\.?\s+", "", name, flags=re.I).casefold().split())


def mentioned_ids(text, pattern, records):
    ids = [match[0].upper() for match in pattern.finditer(text)]
    ids.extend(code for code, entries in records.items()
               if any(contains(text, match["name"]) for match, _, _ in entries))
    return tuple(dict.fromkeys(ids))


def lab_contact(lab_row, lab_groups, support):
    """Use support from the same unambiguous lab directory subsection."""
    key = scope(lab_row)
    candidates = support.get(key, ())
    if lab_groups.get(key) != 1 or len(candidates) != 1:
        return None
    row, quote = candidates[0]
    contact = re.search(r"\bContact:\s*([\w.+-]+@[\w.-]+\.[A-Za-z]{2,})\b", quote)
    # The source may contain a shared address without naming a person.
    name = re.match(r"Public support:\s*([^,:]+),\s*Lab Assistant\b", quote)
    hours = re.search(r"Desk hours:\s*([^.]+)", quote)
    if not (contact or name):
        return None
    details = []
    if name:
        details.append(f"**{name[1]}**")
    if contact:
        details.append(f"`{contact[1]}`")
    if hours:
        details.append(f"desk hours {hours[1]}")
    return " · ".join(details), row, quote


def project_relationship_fact(part, context, rows):
    """Resolve requested project links and cite each relevant directory record."""
    wants_lab = bool(LAB_REQUEST.search(part))
    wants_lead = bool(LEAD_REQUEST.search(part))
    wants_contact = bool(CONTACT_REQUEST.search(part))
    if not (wants_lab or wants_lead or wants_contact):
        return None

    projects, labs, faculty, support, lab_groups = {}, {}, {}, {}, {}
    for row in rows:
        if not row["file"].startswith("Meridian_Vale_Faculty_Labs_and_Research_"):
            continue
        passage = row["text"].partition("\n")[2]
        if match := PROJECT.match(passage):
            projects.setdefault(match["id"], []).append((match, row, passage))
        elif match := LAB.match(passage):
            labs.setdefault(match["id"], []).append((match, row, passage))
            key = scope(row)
            lab_groups[key] = lab_groups.get(key, 0) + 1
        elif match := FACULTY.match(passage):
            faculty.setdefault(person_key(match["name"]), []).append((match, row, passage))
        elif passage.startswith(("Public support:", "Contact:")):
            support.setdefault(scope(row), []).append((row, passage))

    explicit_labs = mentioned_ids(part, LAB_ID, labs) if wants_contact and not wants_lead else ()
    requested = mentioned_ids(part, PROJECT_ID, projects)
    if explicit_labs and not wants_lab:
        requested = ()
    if not requested and not explicit_labs:
        requested = mentioned_ids(context, PROJECT_ID, projects)
    if wants_contact and not requested and not explicit_labs and re.search(r"\blab\b", part, re.I):
        explicit_labs = mentioned_ids(context, LAB_ID, labs)
    if not requested and not explicit_labs:
        return None
    # A project contact can be about participation rather than lab access.
    if wants_contact and not (explicit_labs or re.search(r"\b(?:lab|laboratory|bench|equipment)\b", part, re.I)):
        wants_contact = False
    if not (wants_lab or wants_lead or wants_contact):
        return None

    replies, sources = [], []
    complete = True

    def cite(row, quote):
        citation = source(row, quote)
        if citation not in sources:
            sources.append(citation)
        return f"[{sources.index(citation) + 1}]"

    targets = [(project_id, None) for project_id in requested]
    if not requested:
        targets = [(None, lab_id) for lab_id in explicit_labs]
    for project_id, lab_id in targets:
        project_ref = ""
        project_label = ""
        if project_id:
            entries = projects.get(project_id, ())
            if len(entries) != 1:
                complete = False
                replies.append(f"I couldn’t verify a unique handbook project for **{project_id}**.")
                continue
            project, row, quote = entries[0]
            project_ref = cite(row, quote)
            project_label = f"**{project['name']} ({project_id})**"
            lab_id = project["lab"]
            if wants_lead:
                matches = faculty.get(person_key(project["lead"]), ())
                if len(matches) == 1:
                    profile, faculty_row, faculty_quote = matches[0]
                    replies.append(f"{project_label} is led by **{project['lead']} ({profile['id']})**. "
                                   f"{project_ref} {cite(faculty_row, faculty_quote)}")
                else:
                    replies.append(f"{project_label} lists **{project['lead']}** as lead. {project_ref} "
                                   "I couldn’t verify a unique faculty profile.")
        if not (wants_lab or wants_contact):
            continue
        entries = labs.get(lab_id, ())
        if len(entries) != 1:
            complete = False
            if project_label:
                replies.append(f"{project_label} lists **{lab_id}**. {project_ref}")
            replies.append(f"I couldn’t verify a unique lab directory entry for **{lab_id}**.")
            continue
        lab, row, quote = entries[0]
        lab_label = f"**{lab['name']} ({lab_id})**"
        lab_ref = cite(row, quote)
        if wants_lab and project_label:
            replies.append(f"{project_label} lists {lab_label} as its lab. {project_ref} {lab_ref}")
        if wants_contact:
            if contact := lab_contact(row, lab_groups, support):
                details, support_row, support_quote = contact
                label = f"{project_label} uses {lab_label}. " if project_label and not wants_lab else ""
                refs = " ".join(ref for ref in (project_ref, lab_ref, cite(support_row, support_quote)) if ref)
                replies.append(f"{label}Lab contact for {lab_label}: {details}. {refs}")
            else:
                complete = False
                label = f"{project_label} uses {lab_label}. " if project_label and not wants_lab else ""
                refs = " ".join(ref for ref in (project_ref, lab_ref) if ref)
                replies.append(f"{label}I couldn’t verify a public contact for {lab_label}. {refs}")
    return {"status": "answer" if complete else "partial" if sources else "missing",
            "reply": "\n\n".join(replies), "sources": sources}
