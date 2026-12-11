"""Run with uv run --locked python -m unittest discover -s evaluation."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from intent import clarification, handbooks
from vocabulary import interpret_text


class QuestionIntentTests(unittest.TestCase):
    def test_typo_and_missing_degree(self):
        query = interpret_text("whats the placemnt % for ece in 2027?")
        self.assertIn("placement rate", query)
        self.assertEqual(handbooks(query), {"Internships"})
        self.assertIn("PhD ECE", clarification(query))

    def test_explicit_degree(self):
        query = interpret_text("placement percentage for btech ECE in 2027")
        self.assertIn("B.Tech", query)
        self.assertIsNone(clarification(query))

    def test_cross_handbook_question(self):
        self.assertEqual(handbooks(interpret_text("tuition and hostel fees")), {"Campus", "Admissions"})

    def test_acronym_and_course_code(self):
        self.assertEqual(interpret_text("who is the HOD of civil engg?"), "who is the Head of Civil Engineering?")
        self.assertIn("BT-ECE", interpret_text("fees for BT-ECE"))
