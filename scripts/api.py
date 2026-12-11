"""Start with uv run --locked uvicorn api:app --app-dir scripts."""
from json import JSONDecodeError

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from log_chat import logged_answer


async def ask(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except (JSONDecodeError, UnicodeDecodeError):
        return JSONResponse({"error": "Expected a JSON request body."}, status_code=400)
    if not isinstance(payload, dict) or not isinstance(payload.get("question"), str) or not payload["question"].strip():
        return JSONResponse({"error": "Provide a non-empty question string."}, status_code=422)

    history = payload.get("history", [])
    if not isinstance(history, list) or not all(
        isinstance(turn, dict) and turn.get("role") in ("user", "assistant")
        and isinstance(turn.get("content"), str) for turn in history
    ):
        return JSONResponse({"error": "History must be a list of user or assistant messages with text content."}, status_code=422)

    try:
        result = await run_in_threadpool(logged_answer, payload["question"], history)
    except RuntimeError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)
    return JSONResponse(result)


app = Starlette(routes=[Route("/ask", ask, methods=["POST"])])
