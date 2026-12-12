"""Regression checks for wrong-programme and wrong-role answers."""
import json
import unittest
from unittest.mock import patch

from meridian_qa.config import CASES
from meridian_qa.qa.answer import answer


class StructuredFactsTests(unittest.TestCase):
    def test_two_ece_cohorts_are_distinct(self):
        for degree, code, rate in (("B.Tech", "BT-ECE", "80.2%"),
                                   ("PhD", "PHD-ECE", "75.0%")):
            result = answer(f"What was the placement rate for {degree} ECE in 2027?")
            self.assertEqual(result["status"], "answer")
            self.assertIn(rate, result["reply"])
            self.assertIn(f"({code})", result["sources"][0]["quote"])
            self.assertIn("Class of 2027", result["sources"][0]["section"])

    def test_compound_queries_preserve_exact_fact(self):
        cases = {case["id"]: case for case in json.loads(CASES.read_text())["cases"]}
        for case_id, fact, page in (("MV-016", "80.2%", 8), ("MV-017", "Prof. Neha Deshmukh", 5)):
            companion = {"status": "answer", "reply": "Companion evidence [1]",
                         "sources": [{"file": "companion.pdf", "page": 1}]}
            with patch("meridian_qa.qa.answer.answer_from_passages", return_value=companion) as prose:
                result = answer(cases[case_id]["question"])
            if case_id == "MV-016":
                prose.assert_not_called()
                self.assertIn("267,000", result["reply"])
            else:
                prose.assert_not_called()
                self.assertIn("Strain Monitoring", result["reply"])
            self.assertEqual(result["status"], "answer")
            self.assertIn(fact, result["reply"])
            self.assertIn("[2]", result["reply"])
            self.assertIn(page, [item["page"] for item in result["sources"]])

    def test_missing_and_ambiguous_placement_rows(self):
        self.assertEqual(answer("What was the placement rate for B.Tech ECE in 2099?")["status"], "missing")
        self.assertEqual(answer("What was the ECE placement rate in 2027?")["status"], "clarify")
        highest = answer("What was the highest B.Tech ECE salary in 2027?")
        self.assertEqual(highest["status"], "missing")
        self.assertNotIn("8.4", highest["reply"])
