"""Check greeting routing and coverage from the published handbook index."""
import unittest
from unittest.mock import patch

from meridian_qa.qa.answer import answer, index


class WelcomeTests(unittest.TestCase):
    def test_standalone_greetings_skip_search_and_chat(self):
        with patch("meridian_qa.qa.answer.chat") as chat, patch("meridian_qa.qa.answer.index") as search:
            for question in ("Hi", "Hello there!", "Hola!", "Good evening.", "नमस्ते", "Hi, how are you?"):
                with self.subTest(question=question):
                    reply = answer(question)
                    self.assertEqual(reply["kind"], "welcome")
                    self.assertIn("What would you like", reply["reply"])
                    self.assertIn("admissions", reply["reply"])
            chat.assert_not_called()
            search.assert_not_called()

    def test_greeting_can_prefix_an_actual_question(self):
        reply = answer("Hi, list PhD programmes")
        self.assertEqual(reply["status"], "answer")
        self.assertIn("4 PhD programmes", reply["reply"])
        self.assertTrue(reply["sources"])

    def test_coverage_distinguishes_snapshot_and_placement_cutoff(self):
        coverage = index().coverage()
        self.assertEqual(coverage["academic_years"], ["2027-28"])
        self.assertEqual(coverage["latest_document_snapshot"], "2027-08-02")
        self.assertEqual(coverage["latest_placement_reporting_cutoff"], "2027-07-31")
