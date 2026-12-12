"""HTTP controllers for answering questions and grading saved replies."""
import sqlite3

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from meridian_qa.llm.settings import model_settings
from meridian_qa.memory.store import load_exchange
from meridian_qa.qa.answer import index
from meridian_qa.qa.evaluation import grade, reference_case
from meridian_qa.memory.service import record_answer
from meridian_qa.api.json_api import error_response, read_body


async def coverage(request: Request) -> JSONResponse:
    try:
        data = await run_in_threadpool(lambda: index().coverage())
    except (OSError, sqlite3.Error, ValueError):
        return error_response("The handbook index is unavailable.", 503)
    return JSONResponse(data)


async def ask(request: Request) -> JSONResponse:
    payload = await read_body(request)
    if payload is None:
        return error_response("Expected a JSON object.", 400)
    if not isinstance(payload.get("question"), str) or not payload["question"].strip():
        return error_response("Provide a non-empty question string.", 422)
    history = payload.get("history", [])
    if not isinstance(history, list) or not all(
        isinstance(turn, dict) and turn.get("role") in ("user", "assistant")
        and isinstance(turn.get("content"), str) for turn in history
    ):
        return error_response("History must be a list of user or assistant messages with text content.", 422)
    exchange = await run_in_threadpool(record_answer, payload["question"], history)
    if "error" in exchange:
        return JSONResponse({"exchange_id": exchange["id"], "error": exchange["error"]}, status_code=503)
    return JSONResponse(exchange["response"] | {"exchange_id": exchange["id"]})


async def evaluate_exchange(request: Request) -> JSONResponse:
    payload = await read_body(request)
    if payload is None or not isinstance(payload.get("exchange_id"), str):
        return error_response("Provide an exchange_id in a JSON object.", 422)
    exchange = await run_in_threadpool(load_exchange, payload["exchange_id"])
    if exchange is None:
        return error_response("Exchange not found.", 404)
    if "response" not in exchange:
        return error_response("The saved request has no answer to grade.", 409)
    try:
        case = reference_case(exchange, payload)
    except ValueError as exc:
        return error_response(str(exc), 422)
    try:
        judge = model_settings("judge")
        score = await run_in_threadpool(grade, case, exchange["response"], judge.model)
    except (RuntimeError, ValueError) as exc:
        return error_response(str(exc), 503)
    return JSONResponse({"exchange_id": exchange["id"], "case_id": case.get("id"),
                         "answer_model": exchange["answer_model"],
                         "answer_provider": exchange.get("answer_provider", "ollama"),
                         "judge_provider": judge.provider, "judge_model": judge.model} | score)
