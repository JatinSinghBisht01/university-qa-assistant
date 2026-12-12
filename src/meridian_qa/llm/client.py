"""Provider-neutral structured chat used by the QA workflow."""
import json

from meridian_qa.llm import ollama, openai_compatible
from meridian_qa.llm.settings import model_settings

PROVIDERS = {"ollama": ollama, "openai-compatible": openai_compatible}
STRING = {"type": "string"}


def obj(fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


def matches_schema(value, schema):
    """Check the JSON Schema subset used by the application's chat contracts."""
    converters = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool}
    kind = schema.get("type")
    if kind and type(value) is not converters[kind]:
        return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    if kind == "object":
        fields = schema.get("properties", {})
        return (all(key in value for key in schema.get("required", []))
                and (schema.get("additionalProperties", True) or value.keys() <= fields.keys())
                and all(matches_schema(value[key], rule) for key, rule in fields.items() if key in value))
    if kind == "array":
        return all(matches_schema(item, schema["items"]) for item in value)
    if kind == "integer":
        return schema.get("minimum", value) <= value <= schema.get("maximum", value)
    return True


def chat(instruction, payload, schema, examples=(), *, model=None, role="answer"):
    settings = model_settings(role, model=model)
    messages = [{"role": "system", "content": instruction}]
    for request, response in examples:
        messages.extend([{"role": "user", "content": json.dumps(request)},
                         {"role": "assistant", "content": json.dumps(response)}])
    messages.append({"role": "user", "content": json.dumps(payload, ensure_ascii=False)})
    try:
        output = PROVIDERS[settings.provider].complete(settings, messages, schema)
        result = json.loads(output)
    except (KeyError, IndexError, TypeError, ValueError):
        raise RuntimeError(f"{settings.provider} did not return a structured answer.") from None
    if not matches_schema(result, schema):
        raise RuntimeError(f"{settings.provider} returned an answer that does not match the requested schema.")
    return result
