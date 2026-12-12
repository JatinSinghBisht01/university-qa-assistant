"""Check previously failing questions against the published index."""
import json
import unittest
from unittest.mock import patch

from meridian_qa.config import CASES
from meridian_qa.qa.answer import answer
from meridian_qa.qa.intent import fee_clarification


class SavedReportRegressionTests(unittest.TestCase):
    def test_fee_clarification_excludes_grants_and_refunds(self):
        self.assertIsNone(fee_clarification("how much tuition does it cover?",
                                            "What household income qualifies for the Access Grant?"))
        self.assertIsNone(fee_clarification("how much of my fee is refunded?",
                                            "If I withdraw on day 7, how much of my fee is refunded?"))

    def test_deadline_followup_and_internship_answer_use_indexed_evidence(self):
        cases = {case["id"]: case for case in json.loads(CASES.read_text())["cases"]}
        for case_id, terms, source_count in [
            ("MV-001", ["15 June 2027", "11:59 p.m."], 1),
            ("MV-019", ["2 credits", "Semester 7"], 2),
            ("MV-022", ["BT-ECE", "2027", "65 of 81 eligible", "80.2%"], 1),
        ]:
            with self.subTest(case_id=case_id), patch("meridian_qa.qa.answer.chat") as model:
                case = cases[case_id]
                reply = answer(case["question"], case.get("history", []))
                model.assert_not_called()
                self.assertEqual(reply["status"], "answer")
                self.assertEqual(len({source["file"] for source in reply["sources"]}), source_count)
                for term in terms:
                    self.assertIn(term, reply["reply"])
