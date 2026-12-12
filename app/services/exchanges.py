"""Generate and capture replies for later evaluation."""
from datetime import datetime, timezone
import os
from uuid import uuid4

from app.models.exchanges import save_exchange
from app.services.answer import answer


def record_answer(question, history):
    exchange = {"id": uuid4().hex, "question": question, "history": history,
                "answer_model": os.getenv("OLLAMA_MODEL", "llama3.2"),
                "created_at": datetime.now(timezone.utc).isoformat()}
    try:
        exchange["response"] = answer(question, history)
    except RuntimeError as exc:
        exchange["error"] = str(exc)
    save_exchange(exchange)
    return exchange
