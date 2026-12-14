"""Ollama embeddings shared by offline indexing and ranked retrieval."""
from dataclasses import dataclass
import json
import math
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DOCUMENT_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


@dataclass(frozen=True)
class OllamaEmbeddings:
    model: str
    base_url: str

    @classmethod
    def from_env(cls):
        return cls(
            os.getenv("EMBEDDING_MODEL", "nomic-embed-text:v1.5"),
            os.getenv("EMBEDDING_BASE_URL", "http://127.0.0.1:11434").rstrip("/"),
        )

    @property
    def prefixes(self):
        """Return the document and query instructions expected by the model."""
        family = self.model.rsplit("/", 1)[-1].split(":", 1)[0]
        if family == "embeddinggemma-2":
            return "title: none | text: ", "task: search result | query: "
        return DOCUMENT_PREFIX, QUERY_PREFIX

    def _request(self, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = Request(self.base_url + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=120) as response:
                return json.load(response)
        except HTTPError as exc:
            with exc:
                try:
                    detail = json.load(exc).get("error")
                except (ValueError, AttributeError, OSError):
                    detail = None
            raise RuntimeError(f"Ollama embedding request failed (HTTP {exc.code}): {detail or self.model}") from None
        except (URLError, OSError, ValueError):
            raise RuntimeError("Could not reach the Ollama embedding service or read its response.") from None

    def metadata(self):
        response = self._request("/api/tags")
        model = self.model if ":" in self.model.rsplit("/", 1)[-1] else self.model + ":latest"
        for entry in response.get("models", []):
            if entry.get("name") == model and entry.get("digest"):
                document_prefix, query_prefix = self.prefixes
                return {
                    "provider": "ollama",
                    "model": self.model,
                    "model_digest": entry["digest"],
                    "document_prefix": document_prefix,
                    "query_prefix": query_prefix,
                }
        raise RuntimeError(f"Embedding model {self.model} is unavailable. Run ollama pull {self.model}.")

    def embed(self, texts, *, prefix):
        response = self._request("/api/embed", {
            "model": self.model,
            "input": [prefix + text for text in texts],
            "truncate": False,
        })
        vectors = response.get("embeddings")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise RuntimeError("Ollama returned the wrong number of embeddings.")
        dimension = None
        for vector in vectors:
            if (not isinstance(vector, list) or not vector
                    or any(type(value) not in (int, float) or not math.isfinite(value) for value in vector)
                    or not 0 < math.hypot(*vector) < math.inf):
                raise RuntimeError("Ollama returned an invalid embedding.")
            if dimension is not None and len(vector) != dimension:
                raise RuntimeError("Ollama returned inconsistent embedding dimensions.")
            dimension = len(vector)
        return vectors

    def validate_index(self, index_metadata):
        if index_metadata.get("provider") != "ollama":
            raise RuntimeError("The handbook index was built with a different embedding provider. Rebuild and publish the index.")
        if any(index_metadata.get(key) != value for key, value in self.metadata().items()):
            raise RuntimeError("The configured embedding model or prefixes differ from the handbook index. Rebuild and publish the index.")
