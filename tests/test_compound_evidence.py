"""Regression coverage for complementary evidence in compound questions."""
import unittest
from unittest.mock import patch

from meridian_qa.qa.answer import answer, index
from meridian_qa.qa.evidence import search_evidence


class CompoundEvidenceTests(unittest.TestCase):
    def test_telemetry_skills_retrieval_keeps_project_context(self):
        full = "Who leads the low-power water tank telemetry project and what skills do applicants need?"
        passages = search_evidence(index(), "what skills do applicants need?", k=8, context=full)
        self.assertTrue(any("Basic circuits and Python required" in p["text"] for p in passages))
        self.assertTrue(any("Lead: Dr. Ritika Rao" in p["text"] for p in passages))

    def test_missing_part_is_named_and_supported_part_is_retained(self):
        good = {"status": "answer", "reply": "Dr. Ritika Rao leads it. [1]",
                "sources": [{"page": 4}]}
        missing = {"status": "missing", "reply": "Evidence unavailable.", "sources": []}
        question = "Who leads the materials project and what skills do applicants need?"
        with patch("meridian_qa.qa.answer.answer_from_passages", side_effect=[good, missing]) as generate:
            result = answer(question)
        self.assertEqual(generate.call_count, 2)
        self.assertIn("materials project", generate.call_args.kwargs["context"])
        self.assertEqual(result["status"], "partial")
        self.assertIn("what skills do applicants need?", result["reply"])
        self.assertIn("Dr. Ritika Rao", result["reply"])

    def test_fpga_contact_surfaces_for_both_parts(self):
        full = "Who helps students book FPGA boards, and when is the lab desk open?"
        for part in ("Who helps students book FPGA boards?", "when is the lab desk open?"):
            passages = search_evidence(index(), part, k=8, context=full)
            self.assertTrue(any("Aditi Bansal" in p["text"] and "13:30" in p["text"] for p in passages))
