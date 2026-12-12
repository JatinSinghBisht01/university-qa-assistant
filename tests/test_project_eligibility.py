"""Regression tests for participation conditions and complete project discovery."""
import unittest
from unittest.mock import patch

from meridian_qa.qa.answer import answer, index
from meridian_qa.qa.project_eligibility import active_rules


class ProjectEligibilityTests(unittest.TestCase):
    def test_all_six_active_rules_are_parsed(self):
        rules = list(active_rules(index().records()))
        self.assertEqual(len(rules), 6)
        self.assertTrue(all(rule is not None for _, rule in rules))

    def test_ece_list_includes_cross_department_and_general_matches(self):
        with patch("meridian_qa.qa.answer.chat") as chat:
            result = answer("As a third-year B.Tech ECE student who knows Python, which active projects can I apply for?")
        chat.assert_not_called()
        for value in ("RES-CSE-01", "RES-ECE-01", "RES-EE-01", "Still to confirm: Git",
                      "Still to confirm: Basic circuits", "Still to confirm: Introductory HDL",
                      "Nikhil Varma", "Aditi Bansal"):
            self.assertIn(value, result["reply"])
        for value in ("RES-ECE-02", "RES-CE-01", "RES-ME-01"):
            self.assertNotIn(value, result["reply"])

    def test_year_and_alternate_programme_routes(self):
        second_year = answer("Which projects can I join as a second-year BT-ECE student?")
        self.assertIn("RES-ECE-01", second_year["reply"])
        self.assertNotIn("RES-EE-01", second_year["reply"])
        masters = answer("Which projects can I join as an MT-CSP student?")
        self.assertIn("RES-ECE-01", masters["reply"])
        self.assertNotIn("RES-EE-01", masters["reply"])

    def test_missing_scope_is_explicit(self):
        result = answer("Which projects can I apply for?")
        self.assertEqual(result["status"], "clarify")
        result = answer("Which projects can I join as a B.Tech ECE student?")
        self.assertIn("year of study", result["reply"])
