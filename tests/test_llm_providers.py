"""Check that provider routing preserves structured outputs and credentials."""
import json
import os
import unittest
from unittest.mock import patch

from meridian_qa.llm.client import STRING, chat, obj
from meridian_qa.llm.settings import model_settings


class LLMProviderTests(unittest.TestCase):
    def test_legacy_ollama_configuration(self):
        with patch.dict(os.environ, {"OLLAMA_MODEL": "local", "OLLAMA_JUDGE_MODEL": "local-judge"}, clear=True):
            with patch("meridian_qa.llm.ollama.post_json",
                       return_value={"message": {"content": '{"query":"fees"}'}}) as request:
                self.assertEqual(chat("Rewrite", {}, obj({"query": STRING})), {"query": "fees"})
                settings, path, body = request.call_args.args
                self.assertEqual((settings.provider, path, body["model"]), ("ollama", "/api/chat", "local"))
                self.assertEqual(body["format"], obj({"query": STRING}))
            self.assertEqual(model_settings("judge").model, "local-judge")

    def test_separate_judge_endpoint_and_credentials(self):
        env = {"LLM_PROVIDER": "openai-compatible", "LLM_MODEL": "answer",
               "LLM_BASE_URL": "http://localhost:9000/v1", "LLM_API_KEY": "answer-key",
               "LLM_JUDGE_BASE_URL": "http://localhost:9100/v1", "LLM_JUDGE_MODEL": "judge"}
        with patch.dict(os.environ, env, clear=True):
            reply = {"choices": [{"message": {"content": json.dumps({"supported": True})}}]}
            with patch("meridian_qa.llm.openai_compatible.post_json", return_value=reply) as request:
                self.assertEqual(chat("Grade", {}, obj({"supported": {"type": "boolean"}}),
                                      role="judge", model="override"), {"supported": True})
            settings, path, body = request.call_args.args
            self.assertEqual(settings.base_url, env["LLM_JUDGE_BASE_URL"])
            self.assertEqual(settings.api_key, "")
            self.assertEqual(path, "/chat/completions")
            self.assertEqual(body["model"], "override")
            self.assertEqual(body["response_format"]["type"], "json_schema")
            self.assertTrue(body["response_format"]["json_schema"]["strict"])
            self.assertEqual(model_settings().api_key, "answer-key")

    def test_roles_can_use_different_providers_and_reject_bad_schema(self):
        env = {"LLM_PROVIDER": "ollama", "LLM_JUDGE_PROVIDER": "openai-compatible",
               "LLM_JUDGE_MODEL": "cloud", "LLM_JUDGE_API_KEY": "judge-key"}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(model_settings().provider, "ollama")
            with patch("meridian_qa.llm.openai_compatible.post_json",
                       return_value={"choices": [{"message": {"content": '{"supported":"yes"}'}}]}):
                with self.assertRaisesRegex(RuntimeError, "does not match"):
                    chat("Grade", {}, obj({"supported": {"type": "boolean"}}), role="judge")
