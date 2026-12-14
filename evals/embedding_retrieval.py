"""Measure warm ranked retrieval before adjacent-passage expansion."""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from meridian_qa.config import INDEX
from meridian_qa.retrieval.handbooks import Retriever, SearchQuery

SOURCE_SHA256 = "7af30143b31ba7ad7c62d0a5e46a122c7ec229d8edb76bf547a3d369571d7b36"

# Passage IDs refer to the unchanged 2027–28 corpus. Compound queries are
# pre-split to isolate retrieval from intent classification and generation.
CASES = (
    ("later_term_refund", ("I paid in advance for a term that never started. What comes back?",), (89,)),
    ("hostel_cancellation", ("How much of my accommodation and meals payment comes back if I leave early?",), (90,)),
    ("exam_accommodation", ("Can I get extra time in my test and how much notice do I need to give?",), (139,)),
    ("counselling_privacy", ("Who is allowed to know I went to a wellbeing appointment?",), (141,)),
    ("grievance_timeline", ("When should I hear back after submitting a complaint?",), (148,)),
    ("ai_disclosure", ("Do I have to say I used a chatbot for coursework?",), (195,)),
    ("integrity_appeal", ("How do I challenge a finding of academic cheating?",), (199,)),
    ("internship_changes", ("What do I do if my employer changes my work schedule mid-internship?",), (275,)),
    ("ctc_definition", ("Does the published pay figure include benefits and variable compensation?",), (293,)),
    ("practical_reassessment", ("Can I retake a lab final I missed after finishing the lab work?",), (340,)),
    ("remarking_algorithm", ("What happens if two exam markers disagree a lot on my score?",), (342,)),
    ("compound_exam", ("How is my written script marked again?", "Can a viva score be revaluated?"), (342, 343)),
    ("compound_support", ("How do I book a free wellbeing consultation?", "Can I request study accommodations before enrolment?"), (140, 138)),
    ("compound_withdrawal", ("Can I recover prepaid tuition for an unstarted term?", "Can I get unused dining charges back after moving out?"), (89, 90)),
)


def benchmark(index=INDEX):
    retriever = Retriever(index.resolve())
    if retriever.meta.get("source_sha256") != SOURCE_SHA256:
        raise ValueError("The benchmark passage IDs refer to a different handbook snapshot.")
    records = {row["id"]: row for row in retriever.records()}
    retriever._rank_many([SearchQuery("scholarship eligibility", "scholarship eligibility")])
    results = []
    for id_, questions, expected in CASES:
        queries = [SearchQuery(question, question) for question in questions]
        start = perf_counter()
        rankings = retriever._rank_many(queries)
        elapsed = (perf_counter() - start) * 1000
        ranks = [ranking.index(target) + 1 if target in ranking else None
                 for ranking, target in zip(rankings, expected, strict=True)]
        results.append({
            "id": id_, "queries": questions, "expected_ids": expected,
            "expected_sections": [records[target]["section"] for target in expected],
            "top_five_by_query": [ranking[:5] for ranking in rankings],
            "expected_ranks": ranks, "latency_ms": round(elapsed, 2),
        })
    hits = [[rank is not None and rank <= 5 for rank in row["expected_ranks"]] for row in results]
    return {
        "index": retriever.meta,
        "evidence_hits_at_1": sum(rank == 1 for row in results for rank in row["expected_ranks"]),
        "evidence_hits_at_5": sum(sum(parts) for parts in hits),
        "evidence_targets": sum(map(len, hits)),
        "complete_cases_at_5": sum(all(parts) for parts in hits),
        "cases": len(results),
        "median_warm_case_ms": median(row["latency_ms"] for row in results),
        "results": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=INDEX)
    print(json.dumps(benchmark(parser.parse_args().index), indent=2))
