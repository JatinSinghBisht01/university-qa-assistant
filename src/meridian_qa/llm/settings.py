"""Resolve model settings independently for answering and judging."""
from dataclasses import dataclass, field
import os


@dataclass(frozen=True)
class ModelSettings:
    provider: str
    model: str
    base_url: str
    api_key: str = field(repr=False)


DEFAULT_URLS = {
    "ollama": "http://127.0.0.1:11434",
    "openai-compatible": "https://api.openai.com/v1",
}


def model_settings(role="answer", *, model=None):
    answer_provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
    judge = role == "judge"
    provider = os.getenv("LLM_JUDGE_PROVIDER", answer_provider).strip().lower() if judge else answer_provider
    if provider not in DEFAULT_URLS:
        raise RuntimeError(f"Unsupported LLM provider for {role}. Use ollama or openai-compatible.")
    shared = provider == answer_provider
    ollama_default = os.getenv("OLLAMA_MODEL") or "llama3.2" if provider == "ollama" else ""
    answer_model = (os.getenv("LLM_MODEL") or ollama_default) if shared else ollama_default
    judge_model = (os.getenv("LLM_JUDGE_MODEL") or
                   (os.getenv("OLLAMA_JUDGE_MODEL") if provider == "ollama" else None)) if judge else None
    resolved_model = model or judge_model or answer_model
    if not resolved_model:
        name = "LLM_JUDGE_MODEL" if judge and not shared else "LLM_MODEL"
        raise RuntimeError(f"Set {name} to select a model for {role}.")
    base_url = (os.getenv("LLM_BASE_URL") if shared else None) or DEFAULT_URLS[provider]
    api_key = (os.getenv("LLM_API_KEY") if shared else None) or ""
    if judge:
        judge_url = os.getenv("LLM_JUDGE_BASE_URL")
        if judge_url and judge_url.rstrip("/") != base_url.rstrip("/"):
            api_key = ""
        base_url = judge_url or base_url
        api_key = os.getenv("LLM_JUDGE_API_KEY", api_key)
    return ModelSettings(provider, resolved_model, base_url.rstrip("/"), api_key)
