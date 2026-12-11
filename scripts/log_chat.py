"""Run the college chatbot and append each exchange to a Markdown transcript."""
import argparse
import fcntl
from datetime import datetime
from pathlib import Path
import sys

from answer import answer

DEFAULT_LOG = Path(__file__).resolve().parents[1] / "qa_transcript.md"


def format_response(result):
    citations = [f"[{i}] {s['file']}, page {s['page']} — {s['section']}"
                 for i, s in enumerate(result["sources"], 1)]
    return "\n\n".join(filter(None, [result["reply"], "\n".join(citations)]))


def append_exchange(path, question, response):
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    with path.open("a", encoding="utf-8") as log:
        fcntl.flock(log, fcntl.LOCK_EX)
        log.write(f"\n## {stamp}\n\n**Question**\n\n{question}\n\n**Response**\n\n{response}\n")
        log.flush()


def logged_answer(question, history, path=DEFAULT_LOG):
    try:
        result = answer(question, history)
    except RuntimeError as exc:
        append_exchange(path, question, f"Chatbot error: {exc}")
        raise
    append_exchange(path, question, format_response(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", help="Omit to start an interactive session")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG, help="Transcript path")
    args = parser.parse_args()
    history = []
    args.log.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            question = args.question if args.question is not None else input("You: ")
            if not question.strip():
                break
            failed = False
            try:
                result = logged_answer(question, history, args.log)
                response = format_response(result)
            except RuntimeError as exc:
                response = f"Chatbot error: {exc}"
                failed = True
            print(response, flush=True)
            if not failed:
                history.extend([{"role": "user", "content": question},
                                {"role": "assistant", "content": result["reply"]}])
            if args.question is not None:
                return int(failed)
        except (EOFError, KeyboardInterrupt):
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
