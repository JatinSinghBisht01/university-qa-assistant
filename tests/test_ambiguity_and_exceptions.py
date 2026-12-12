"""Regression cases for scope clarification and attendance policy."""
import unittest

from meridian_qa.qa.answer import answer
from meridian_qa.qa.intent import fee_clarification


class AmbiguityAndExceptionsTests(unittest.TestCase):
    def test_fee_scope(self):
        result = answer("How much will Mechanical cost me?")
        self.assertEqual(result["status"], "clarify")
        for detail in ("degree", "housing", "semester"):
            self.assertIn(detail, result["reply"])
        self.assertIsNone(fee_clarification("first-year tuition for B.Tech Mechanical", ""))
        self.assertIn("branch", fee_clarification("first-year B.Tech tuition", "first-year B.Tech tuition"))

    def test_placement_scope(self):
        result = answer("What was the placement rate?")
        self.assertEqual(result["status"], "clarify")
        self.assertIn("graduating year", result["reply"])
        self.assertIn("specific programme", result["reply"])
        overall = answer("What was the overall placement rate in 2027?")
        self.assertEqual(overall["status"], "answer")
        self.assertIn("76.3%", overall["reply"])

    def test_attendance_exception_and_boundaries(self):
        for attendance, expected in (
            (64, "below the 65%"),
            (65, "approves condonation"),
            (70, "within five working days"),
            (75, "meet the 75% attendance requirement"),
        ):
            with self.subTest(attendance=attendance):
                result = answer(f"Can I sit a theory exam with {attendance}% attendance?")
                self.assertEqual(result["status"], "answer")
                self.assertIn(expected, result["reply"])
                self.assertIn("Below 65%, condonation is unavailable.", result["sources"][0]["quote"])
