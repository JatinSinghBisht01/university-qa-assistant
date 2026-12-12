"""Verify status reporting and grading on the known failure patterns."""
import json
import unittest
from unittest.mock import patch

from app.config import CASES
from app.services.answer import MISSING, answer_from_passages
from app.services.evaluation import grade


class AnswerGradingTests(unittest.TestCase):
    def test_rejected_extra_does_not_make_a_complete_reply_partial(self):
        claims = [
            {"source": 1, "claim": "Apply 15 days in advance.", "quote": "15 days", "required": True},
            {"source": 1, "claim": "Bring ID.", "quote": "Bring ID.", "required": False},
        ]
        passage = {"file": "guide.pdf", "section": "Exams", "page": 1, "text": "Apply 15 days in advance."}
        with patch("app.services.answer.index") as index, patch("app.services.answer.chat") as chat:
            index.return_value.retrieve.return_value = [passage]
            chat.return_value = {"status": "answer", "claims": claims, "missing_detail": ""}
            result = answer_from_passages("When do I apply?")
            self.assertEqual(result["status"], "answer")
            self.assertNotIn("Bring ID", result["reply"])
            claims[1]["required"] = True
            self.assertEqual(answer_from_passages("When do I apply and what should I bring?")["status"], "partial")

    def test_report_grades_content_status_and_citations_independently(self):
        cases = {case["id"]: case for case in json.loads(CASES.read_text())["cases"]}
        reply = {"status": "partial", "reply": "Apply at least 15 working days before the exam. [1]",
                 "sources": [{"file": "guide.pdf", "page": 1, "quote": "15 working days"}]}
        optimistic = {"correct": True, "complete": True, "supported": True, "reason": "Test"}
        with patch("app.services.evaluation.chat", return_value=optimistic):
            result = grade(cases["MV-011"], reply, "test")
            self.assertEqual(result["dimensions"], {"answer_content": True, "citation_support": True,
                                                     "response_status": False})
            wrong = {"status": "answer", "reply": "75.0%", "sources": [
                {"file": "placements.pdf", "page": 8, "quote": "PHD-ECE | Rate: 75.0%"}]}
            result = grade(cases["MV-015"], wrong, "test")
            self.assertFalse(result["dimensions"]["answer_content"])
            self.assertFalse(result["dimensions"]["citation_support"])

    def test_generic_abstention_passes_unanswered_case(self):
        case = {"type": "unanswered", "sources": []}
        with patch("app.services.evaluation.chat") as chat:
            self.assertEqual(grade(case, {"status": "missing", "reply": MISSING, "sources": []}, "test")["outcome"], "pass")
            chat.assert_not_called()
