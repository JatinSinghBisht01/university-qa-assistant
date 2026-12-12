"""Check relationships across the catalogue, academic and campus handbooks."""
import unittest
from unittest.mock import patch

from meridian_qa.qa.answer import answer, index
from meridian_qa.qa.policy_links import linked_evidence
from meridian_qa.qa.programme_links import CATALOGUE, programme_records


class HandbookLinksTests(unittest.TestCase):
    def test_all_catalogue_codes_link_to_core_handbook_records(self):
        rows = index().records()
        programmes = {match["code"] for row in rows
                      if (match := CATALOGUE.match(row["text"].partition("\n")[2]))}
        self.assertEqual(len(programmes), 17)
        for code in programmes:
            with self.subTest(programme=code):
                links = list(programme_records(rows, code))
                self.assertEqual({kind for kind, _, _ in links},
                                 {"admissions", "tuition", "curriculum", "department", "outcomes"})
                self.assertEqual(sum(kind == "outcomes" for kind, _, _ in links), 2)

    def test_comparisons_use_the_requested_cohort_and_programme(self):
        with patch("meridian_qa.qa.answer.chat") as model:
            by_year = answer("Compare B.Tech ECE placement rates in 2026 and 2027.")
            by_degree = answer("Compare B.Tech and PhD ECE placement rates in 2027.")
            by_branch_and_degree = answer("Compare B.Tech CSE and PhD ECE placement rates in 2027.")
        model.assert_not_called()
        self.assertEqual(by_year["status"], "answer")
        self.assertEqual([s["section"].split()[-1] for s in by_year["sources"]], ["2026", "2027"])
        self.assertIn("75.3%", by_year["reply"])
        self.assertIn("80.2%", by_year["reply"])
        self.assertIn("75.0%", by_degree["reply"])
        self.assertTrue(any("PHD-ECE" in s["quote"] for s in by_degree["sources"]))
        self.assertEqual(len(by_branch_and_degree["sources"]), 2)
        self.assertIn("BT-CSE", by_branch_and_degree["reply"])
        self.assertIn("PHD-ECE", by_branch_and_degree["reply"])
        self.assertNotIn("BT-ECE", by_branch_and_degree["reply"])

    def test_named_entities_and_completed_project(self):
        cases = [
            ("How do I renew the GATE Tuition Scholarship?", "7.5/10", "annual renewal form"),
            ("How do I join SOC-DEB?", "Tournament teams", "Student Portal"),
            ("What stops does the North Circuit serve?", "Library Junction", "North Transit Exchange"),
            ("Can I join RES-ECE-02?", "listed as completed", "Classroom Acoustic Monitoring Prototype"),
        ]
        with patch("meridian_qa.qa.answer.chat") as model:
            for question, first, second in cases:
                with self.subTest(question=question):
                    result = answer(question)
                    self.assertEqual(result["status"], "answer")
                    self.assertIn(first, result["reply"])
                    self.assertIn(second, result["reply"])
            model.assert_not_called()

    def test_policy_evidence_crosses_the_right_handbook_boundary(self):
        rows = index().records()
        for question, filenames in [
            ("What do hostel fees cover, and how do I cancel my room?",
             ("Admissions_Fees", "Campus_Life")),
            ("How do I file an academic integrity appeal and who owns the policy?",
             ("College_Identity", "Campus_Life")),
            ("Can I request revaluation for written exam marks?",
             ("Programmes_and_Examinations", "Campus_Life")),
        ]:
            with self.subTest(question=question):
                linked = linked_evidence(question, rows)
                self.assertTrue(all(any(name in item["file"] for item in linked) for name in filenames))

    def test_programme_lab_links_exclude_other_departments(self):
        linked = linked_evidence("Which labs does MT-CSP use?", index().records())
        self.assertTrue(any("LAB-SEL" in row["text"] for row in linked))
        self.assertFalse(any("LAB-PVL" in row["text"] for row in linked))
