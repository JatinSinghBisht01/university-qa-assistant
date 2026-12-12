"""Validate cited quotes and assemble the grounded answer."""
import re

MISSING = "I couldn’t verify that information in the retrieved Meridian Vale handbook passages."


def claim_key(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def validate_answer(result, passages):
    status = result.get("status")
    if status == "clarify" and result.get("clarification", "").strip():
        return {"status": status, "reply": result["clarification"], "sources": []}
    sources = []
    lines = []
    accepted_claims = set()
    rejected_required = set()
    if status in ("answer", "partial"):
        for item in result.get("claims", []):
            n = item.get("source")
            quote = item.get("quote", "").strip()
            claim = item.get("claim", "").strip()
            key = claim_key(claim)
            if type(n) is not int or not 1 <= n <= len(passages) or not quote or not claim:
                if item.get("required", True):
                    rejected_required.add(key)
                continue
            passage = passages[n - 1]
            if " ".join(quote.split()) not in " ".join(passage["text"].split()):
                if item.get("required", True):
                    rejected_required.add(key)
                continue
            if key in accepted_claims:
                continue
            accepted_claims.add(key)
            sources.append({key: passage[key] for key in ("file", "page", "section")} | {"quote": quote})
            lines.append(f"{claim} [{len(sources)}]")
    if not lines:
        return {"status": "missing", "reply": MISSING, "sources": []}
    rejected_required -= accepted_claims
    missing_detail = result.get("missing_detail", "").strip()
    duplicate_notice = bool(missing_detail and claim_key(missing_detail) in accepted_claims)
    if duplicate_notice:
        missing_detail = ""
        if not rejected_required:
            status = "answer"
    if rejected_required or missing_detail:
        status = "partial"
    if missing_detail:
        lines.append(f"Couldn’t verify this requested detail: {missing_detail}")
    elif rejected_required:
        lines.append("One or more requested details lacked a verifiable citation.")
    elif status == "partial":
        lines.append("I couldn’t verify every requested detail.")
    return {"status": status, "reply": "\n".join(lines), "sources": sources}
