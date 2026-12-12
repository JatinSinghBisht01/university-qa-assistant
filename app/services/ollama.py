"""Structured local Ollama calls for answer generation and evaluation."""
import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen


def chat(instruction, payload, schema, examples=(), *, model=None):
    messages = [{"role": "system", "content": instruction}]
    for request, response in examples:
        messages.extend([{"role": "user", "content": json.dumps(request)},
                         {"role": "assistant", "content": json.dumps(response)}])
    messages.append({"role": "user", "content": json.dumps(payload, ensure_ascii=False)})
    body = {"model": model or os.getenv("OLLAMA_MODEL", "llama3.2"), "stream": False,
            "options": {"temperature": 0, "num_ctx": 8192}, "format": schema,
            "messages": messages}
    request = Request("http://127.0.0.1:11434/api/chat", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=120) as response:
            return json.loads(json.load(response)["message"]["content"])
    except (URLError, TimeoutError) as exc:
        raise RuntimeError("Unable to use local Ollama. Run 'ollama serve' and check "
                           "that the model selected by OLLAMA_MODEL is installed.") from exc


def obj(fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


STRING = {"type": "string"}
