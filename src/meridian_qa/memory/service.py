"""Generate and capture replies for later evaluation."""
from datetime import datetime, timezone
from uuid import uuid4

from meridian_qa.llm.settings import model_settings
from meridian_qa.memory.store import save_exchange
from meridian_qa.qa.answer import answer


def record_answer(question, history):
    exchange = {"id": uuid4().hex, "question": question, "history": history,
                "created_at": datetime.now(timezone.utc).isoformat()}
    try:
        settings = model_settings()
        exchange.update(answer_provider=settings.provider, answer_model=settings.model)
        exchange["response"] = answer(question, history)
    except RuntimeError as exc:
        exchange["error"] = str(exc)
    save_exchange(exchange)
    return exchange
