"""Send a JSON request and report provider failures without exposing credentials."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def post_json(settings, path, body):
    headers = {"Content-Type": "application/json"}
    if settings.api_key:
        headers["Authorization"] = f"Bearer {settings.api_key}"
    try:
        request = Request(settings.base_url + path, data=json.dumps(body).encode(), headers=headers)
        with urlopen(request, timeout=120) as response:
            return json.load(response)
    except HTTPError as exc:
        exc.close()
        raise RuntimeError(f"{settings.provider} rejected the LLM request (HTTP {exc.code}).") from None
    except (URLError, OSError, ValueError) as exc:
        raise RuntimeError(f"Could not complete the LLM request to {settings.provider}.") from None
