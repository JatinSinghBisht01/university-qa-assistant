"""Adapter for Ollama's native chat endpoint."""
from meridian_qa.llm.transport import post_json


def complete(settings, messages, schema):
    result = post_json(settings, "/api/chat", {
        "model": settings.model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": 0, "num_ctx": 8192},
        "format": schema,
    })
    return result["message"]["content"]
