import unittest
from unittest.mock import patch

from meridian_qa.retrieval.embeddings import DOCUMENT_PREFIX, OllamaEmbeddings, QUERY_PREFIX


class EmbeddingTests(unittest.TestCase):
    def setUp(self):
        self.embedder = OllamaEmbeddings("nomic-embed-text:v1.5", "http://localhost:11434")

    def test_batch_uses_role_prefix_and_disables_truncation(self):
        for prefix in (DOCUMENT_PREFIX, QUERY_PREFIX):
            with self.subTest(prefix=prefix), patch.object(
                OllamaEmbeddings, "_request", return_value={"embeddings": [[1, 0], [0, 1]]},
            ) as request:
                self.embedder.embed(["one", "two"], prefix=prefix)
                request.assert_called_once_with("/api/embed", {
                    "model": self.embedder.model,
                    "input": [prefix + "one", prefix + "two"],
                    "truncate": False,
                })

    def test_apple_index_rejected_before_network_request(self):
        with patch.object(OllamaEmbeddings, "_request") as request:
            with self.assertRaisesRegex(RuntimeError, "Rebuild and publish"):
                self.embedder.validate_index({"model": "Apple NLEmbedding", "dimension": "512"})
            request.assert_not_called()

    def test_changed_digest_rejected_even_when_dimension_matches(self):
        index = {"provider": "ollama", "model": self.embedder.model, "model_digest": "old",
                 "document_prefix": DOCUMENT_PREFIX, "query_prefix": QUERY_PREFIX, "dimension": "768"}
        with patch.object(OllamaEmbeddings, "_request", return_value={
            "models": [{"name": self.embedder.model, "digest": "new"}],
        }):
            with self.assertRaisesRegex(RuntimeError, "Rebuild and publish"):
                self.embedder.validate_index(index)

    def test_gemma_uses_its_retrieval_prefixes(self):
        embedder = OllamaEmbeddings("embeddinggemma-2:270m-q8_0-text", "http://localhost:11434")
        with patch.object(OllamaEmbeddings, "_request", return_value={
            "models": [{"name": embedder.model, "digest": "gemma-digest"}],
        }):
            metadata = embedder.metadata()
        self.assertEqual(metadata["document_prefix"], "title: none | text: ")
        self.assertEqual(metadata["query_prefix"], "task: search result | query: ")
