"""JSON request and response representation for the HTTP API."""
import json

from starlette.responses import JSONResponse


async def read_body(request):
    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return body if isinstance(body, dict) else None


def error_response(message, status_code):
    return JSONResponse({"error": message}, status_code=status_code)
