"""HTTP client shared by the Streamlit actions."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class ApiError(RuntimeError):
    """A request failed or the backend returned an error."""


def request_json(route, payload=None):
    base_url = os.getenv("MERIDIAN_QA_API_URL", "http://127.0.0.1:8000").rstrip("/")
    request = Request(f"{base_url}/{route}", data=json.dumps(payload).encode() if payload is not None else None,
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=300) as response:
            return json.load(response)
    except HTTPError as exc:
        with exc:
            try:
                detail = json.load(exc).get("error")
            except (ValueError, AttributeError):
                detail = None
        raise ApiError(detail or f"The backend returned HTTP {exc.code}.") from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise ApiError(f"Could not complete the request to {base_url}.") from exc


def post(route, payload):
    return request_json(route, payload)
