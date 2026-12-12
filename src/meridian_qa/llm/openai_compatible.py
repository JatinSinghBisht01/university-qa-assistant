"""Adapter for Chat Completions endpoints that support JSON Schema output."""
from meridian_qa.llm.transport import post_json


def complete(settings, messages, schema):
    result = post_json(settings, "/chat/completions", {
        "model": settings.model,
        "messages": messages,
        "stream": False,
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "meridian_qa_response", "strict": True, "schema": schema,
        }},
    })
    return result["choices"][0]["message"]["content"]
