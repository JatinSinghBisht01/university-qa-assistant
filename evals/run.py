"""Run Meridian Vale QA cases and save a JSON evaluation report."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from time import perf_counter

from meridian_qa.config import CASES, ROOT
from meridian_qa.llm.settings import model_settings
from meridian_qa.qa.answer import answer
from meridian_qa.qa.evaluation import grade


def evaluate(case, judge_model):
    record = {"case": case}
    start = perf_counter()
    try:
        response = answer(case["question"], case.get("history", []))
    except (RuntimeError, ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        return record | {"outcome": "error", "stage": "answer", "error": str(exc)}
    record.update(response=response, answer_seconds=round(perf_counter() - start, 3))
    start = perf_counter()
    try:
        return record | grade(case, response, judge_model) | {"judge_seconds": round(perf_counter() - start, 3)}
    except (RuntimeError, ValueError, KeyError, OSError) as exc:
        return record | {"outcome": "error", "stage": "judge", "error": str(exc)}


def regrade(case, saved, judge_model):
    record = {"case": case}
    original = saved["case"]
    if any(case.get(key, []) != original.get(key, []) for key in ("question", "history")):
        return record | {"outcome": "error", "stage": "replay", "error": "Question or history changed."}
    if "response" not in saved:
        return record | {"outcome": "error", "stage": "replay", "error": "No saved reply to grade."}
    record["response"] = saved["response"]
    start = perf_counter()
    try:
        return record | grade(case, record["response"], judge_model) | {
            "judge_seconds": round(perf_counter() - start, 3)}
    except (RuntimeError, ValueError, KeyError, OSError) as exc:
        return record | {"outcome": "error", "stage": "judge", "error": str(exc)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", help="Run a case ID. Repeat to select multiple cases.")
    parser.add_argument("--judge-model", help="Model override for the configured judge provider.")
    parser.add_argument("--from-report", type=Path, help="Regrade saved replies against current reference cases.")
    parser.add_argument("--output", type=Path, help="JSON report path.")
    args = parser.parse_args()

    dataset = CASES
    cases = json.loads(dataset.read_text(encoding="utf-8"))["cases"]
    if args.case:
        unknown = set(args.case) - {case["id"] for case in cases}
        if unknown:
            parser.error(f"Unknown case IDs: {', '.join(sorted(unknown))}")
        cases = [case for case in cases if case["id"] in args.case]
    prior = json.loads(args.from_report.read_text(encoding="utf-8")) if args.from_report else None
    saved = {record["case"]["id"]: record for record in prior["results"]} if prior else {}
    if prior:
        unmatched = [case["id"] for case in cases if args.case and case["id"] not in saved]
        if unmatched:
            parser.error(f"Cases absent from saved report: {', '.join(unmatched)}")
        cases = [case for case in cases if case["id"] in saved]
    try:
        judge = model_settings("judge", model=args.judge_model)
        if prior:
            answer_model = prior["answer_model"]
            answer_provider = prior.get("answer_provider", "ollama")
        else:
            settings = model_settings()
            answer_model, answer_provider = settings.model, settings.provider
    except RuntimeError as exc:
        parser.error(str(exc))
    stamp = datetime.now(timezone.utc)
    output = args.output or ROOT / "evals" / "reports" / f"{stamp:%Y%m%dT%H%M%S%fZ}.json"

    results = []
    counts = Counter()
    by_type = defaultdict(Counter)
    dimension_counts = defaultdict(Counter)
    for case in cases:
        result = regrade(case, saved[case["id"]], judge.model) if prior else evaluate(case, judge.model)
        results.append(result)
        outcome = result["outcome"]
        counts[outcome] += 1
        by_type[case["type"]][outcome] += 1
        detail = result.get("error") or result["judge"]["reason"]
        failed = []
        for dimension, passed in result.get("dimensions", {}).items():
            dimension_counts[dimension]["pass" if passed else "fail"] += 1
            if not passed:
                failed.append(dimension)
        if failed:
            detail = f"{', '.join(failed)}. {detail}"
        print(f"{case['id']} {outcome.upper()} — {detail}", flush=True)

    report = {"started_at": stamp.isoformat(), "dataset": str(dataset.relative_to(ROOT)),
              "answer_model": answer_model, "answer_provider": answer_provider,
              "judge_model": judge.model, "judge_provider": judge.provider, "total": len(results),
              "counts": dict(counts), "by_type": dict(by_type),
              "dimension_counts": dict(dimension_counts), "results": results}
    if args.from_report:
        report["regraded_from"] = str(args.from_report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{counts['pass']}/{len(results)} passed, {counts['fail']} failed, {counts['error']} errors")
    print(f"Report: {output}")
    return 2 if counts["error"] else int(bool(counts["fail"]))


if __name__ == "__main__":
    raise SystemExit(main())
