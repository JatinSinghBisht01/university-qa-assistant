"""Check project-to-lab relationships and their citations."""
import unittest
from unittest.mock import patch

from meridian_qa.qa.answer import answer, index
from meridian_qa.qa.relationships import project_relationship_fact


class ProjectLabTests(unittest.TestCase):
    def test_project_code_and_name_link_to_the_same_lab(self):
        with patch("meridian_qa.qa.answer.chat") as chat:
            for query in ("Which lab supports RES-ECE-01?",
                          "Which lab is the Low-Power Water Tank Telemetry project based in?"):
                result = answer(query)
                self.assertEqual(result["status"], "answer")
                self.assertIn("Signals and Embedded Systems Lab (LAB-SEL)", result["reply"])
                project, lab = result["sources"]
                self.assertIn("Lab: LAB-SEL", project["quote"])
                self.assertTrue(lab["quote"].startswith("LAB-SEL | Signals and Embedded Systems Lab"))
                self.assertTrue(all(source["page"] == 4 for source in result["sources"]))
            chat.assert_not_called()

    def test_two_projects_keep_their_own_lab_citations(self):
        result = answer("Which labs support RES-ECE-01 and RES-EE-02?")
        self.assertEqual(result["status"], "answer")
        self.assertIn("Power Electronics and VLSI Lab (LAB-PVL)", result["reply"])
        self.assertEqual(len(result["sources"]), 4)
        self.assertIn("Lab: LAB-PVL", result["sources"][2]["quote"])
        self.assertTrue(result["sources"][3]["quote"].startswith("LAB-PVL |"))

    def test_missing_project_or_lab_does_not_guess(self):
        unknown = answer("Which lab supports RES-XX-99?")
        self.assertEqual(unknown["status"], "missing")
        self.assertEqual(unknown["sources"], [])
        query = "Which lab supports RES-ECE-01?"
        rows = [row for row in index().records() if "\nLAB-SEL |" not in row["text"]]
        partial = project_relationship_fact(query, query, rows)
        self.assertEqual(partial["status"], "partial")
        self.assertEqual(len(partial["sources"]), 1)
        self.assertIn("LAB-SEL", partial["reply"])
        self.assertNotIn("Systems Lab", partial["reply"])

    def test_combined_query_cites_project_lead_lab_and_contact(self):
        question = "Which lab supports RES-ECE-01, who leads it, and whom should I contact about lab access?"
        with patch("meridian_qa.qa.answer.chat") as chat:
            result = answer(question)
        chat.assert_not_called()
        self.assertEqual(result["status"], "answer")
        for value in ("FAC-ECE-01", "LAB-SEL", "Ritika Rao", "Nikhil Varma", "sel.lab@meridianvale.example"):
            self.assertIn(value, result["reply"])
        self.assertEqual(len(result["sources"]), 4)

    def test_shared_lab_does_not_imply_a_shared_project_lead(self):
        result = answer("Who leads RES-ECE-01 and RES-ECE-02?")
        self.assertIn("Ritika Rao (FAC-ECE-01)", result["reply"])
        self.assertIn("Ishan Dutta (FAC-ECE-02)", result["reply"])
        self.assertNotIn("Nikhil Varma", result["reply"])

    def test_ambiguous_profile_keeps_the_source_name(self):
        rows = index().records()
        profile = next(row for row in rows if "\nFAC-ECE-01 |" in row["text"])
        duplicate = profile | {"text": profile["text"].replace("FAC-ECE-01", "FAC-XYZ-01")}
        query = "Who leads RES-ECE-01?"
        result = project_relationship_fact(query, query, (*rows, duplicate))
        self.assertIn("Ritika Rao", result["reply"])
        self.assertIn("couldn’t verify a unique faculty profile", result["reply"])
        self.assertEqual(len(result["sources"]), 1)

    def test_contact_uses_only_the_matching_lab_scope(self):
        rows = index().records()
        query = "What is the lab contact for LAB-SEL?"
        no_support = [row for row in rows if "sel.lab@meridianvale.example" not in row["text"]]
        result = project_relationship_fact(query, query, no_support)
        self.assertEqual(result["status"], "partial")
        self.assertNotIn("Aditi Bansal", result["reply"])
        lab = next(row for row in rows if "\nLAB-SEL |" in row["text"])
        shared_contact = lab | {"text": "Heading\nContact: desk@example.org."}
        result = project_relationship_fact(query, query, (*no_support, shared_contact))
        self.assertEqual(result["status"], "answer")
        self.assertIn("desk@example.org", result["reply"])
        self.assertNotIn("Nikhil Varma", result["reply"])
