"""Normalize known user expressions without rewriting their stored evidence."""
from pathlib import Path
import re

TERMS = Path(__file__).resolve().parents[1] / "vocabulary/college_terms.tsv"


def load_aliases():
    aliases = {}
    for line in TERMS.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            _, canonical, alternatives = line.split("\t")
            for term in alternatives.split("|"):
                key = term.casefold()
                if key in aliases:
                    raise ValueError(f"Duplicate vocabulary entry: {term}")
                aliases[key] = canonical
    return aliases


ALIASES = load_aliases()
# Long phrases take precedence. Keep hyphenated programme codes intact.
PATTERN = re.compile(r"(?<![\w-])(?:" + "|".join(
    re.escape(key) for key in sorted(ALIASES, key=len, reverse=True)
) + r")(?![\w-])", re.I)


def normalize(question):
    normalized = PATTERN.sub(lambda match: ALIASES[match[0].casefold()], question)
    return re.sub(r"\bdepartment head of\b", "Head of", normalized, flags=re.I)


def one_edit(a, b):
    """One insertion, deletion, substitution, or adjacent transposition."""
    if len(a) > len(b):
        return one_edit(b, a)
    if len(b) - len(a) > 1:
        return False
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
    if len(a) != len(b):
        return a[i:] == b[i + 1:]
    return (a[i + 1:] == b[i + 1:] or
            (i + 1 < len(a) and a[i:i+2] == b[i:i+2][::-1] and a[i+2:] == b[i+2:]))


DOMAIN_WORDS = {word for term in ALIASES.values() for word in re.findall(r"[a-z]{6,}", term.lower())}
DOMAIN_WORDS.update(("placement", "scholarship", "semester", "admission", "hostel", "tuition"))


def interpret_text(question):
    def correct(match):
        word = match[0]
        if word in DOMAIN_WORDS or word in ALIASES or word.endswith(("ed", "ing")):
            return word
        candidates = [candidate for candidate in DOMAIN_WORDS if one_edit(word, candidate)]
        return candidates[0] if len(candidates) == 1 else word

    # Resolve explicit aliases before conservative edits. Preserve codes and identifiers.
    text = normalize(question)
    text = re.sub(r"(?<![\w@.-])[a-z]{6,}(?![\w@.-])", correct, text)
    text = re.sub(r"\bplacements?\s*%", "placement rate", text, flags=re.I)
    return normalize(text)
