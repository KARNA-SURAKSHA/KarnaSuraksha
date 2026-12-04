"""Regression tests for Step 8F: Source Attribution & Unsupported-Answer Handling."""

import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services import medical_chat_service as mcs  # noqa: E402


def make_mock_groq(reply_text: str):
    captured = {}

    class MockCompletions:
        def create(self, **kwargs):
            captured["kwargs"] = kwargs
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(content=reply_text),
                    )
                ]
            )

    return SimpleNamespace(chat=SimpleNamespace(completions=MockCompletions())), captured


class TestSourceAttributionStep8F(unittest.TestCase):
    def test_01_relevant_dengue_response_preserves_supporting_source(self):
        reply = (
            "**Dengue** fever causes high fever, severe headache, and pain behind the eyes.\n"
            "- **Warning Signs**: Watch for severe abdominal pain, persistent vomiting, and bleeding.\n"
            "> Seek medical attention promptly."
        )
        mock, _ = make_mock_groq(reply)
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("What are the warning signs of dengue?")
        self.assertTrue(any(s["document_id"] == "DOC001" for s in res["sources"]))

    def test_02_relevant_malaria_response_preserves_supporting_source(self):
        reply = (
            "**Malaria** prevention relies on mosquito-bite protection and vector control.\n"
            "- **Bed Nets**: Sleep under insecticide-treated nets and remove stagnant water.\n"
            "> Seek early testing if fever develops."
        )
        mock, _ = make_mock_groq(reply)
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "How can families in rural areas protect themselves from getting malaria?"
            )
        self.assertGreaterEqual(len(res["sources"]), 1)

    def test_03_prevention_response_with_relevant_source(self):
        reply = (
            "**Handwashing** with soap and clean water prevents infectious diseases.\n"
            "- **Critical Times**: Wash hands before eating and after using the toilet.\n"
            "> Maintain clean sanitation."
        )
        mock, _ = make_mock_groq(reply)
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "When is it most important to wash hands with soap?"
            )
        self.assertTrue(any(s["document_id"] in {"DOC012", "DOC011"} for s in res["sources"]))

    def test_04_irrelevant_retrieved_document_not_displayed(self):
        fake_chunks = [
            {
                "chunk_id": "DOC027_CHUNK_0001",
                "document_id": "DOC027",
                "document_title": "Oral Health and Dental Hygiene Awareness",
                "category": "General Health Guidance",
                "page_reference": 2,
                "text": "Brush teeth twice daily with fluoride toothpaste and floss regularly.",
            },
            {
                "chunk_id": "DOC009_CHUNK_0001",
                "document_id": "DOC009",
                "document_title": "Emergency Symptoms and When to Seek Medical Care",
                "category": "Symptoms and Warning Signs",
                "page_reference": 2,
                "text": "Difficulty breathing, bluish lips, and chest pain are emergency signs.",
            },
        ]
        reply = (
            "Severe **breathing difficulty** and bluish lips require urgent care.\n"
            "- **Seek Emergency Care**: Call emergency services immediately.\n"
            "> Go to the hospital right away."
        )
        mock, _ = make_mock_groq(reply)
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(
            mcs, "Groq", return_value=mock
        ), patch.object(mcs, "retrieve_medical_knowledge", return_value=fake_chunks):
            res = mcs.generate_medical_response_with_sources(
                "Someone is struggling to breathe with bluish lips"
            )
        doc_ids = [s["document_id"] for s in res["sources"]]
        self.assertIn("DOC009", doc_ids)
        self.assertNotIn("DOC027", doc_ids)

    def test_05_unsupported_medical_answer_returns_no_misleading_sources(self):
        # Even if chunks are returned, if LLM declines / lacks support, sources must be []
        fake_chunks = [
            {
                "chunk_id": "DOC001_CHUNK_0001",
                "document_id": "DOC001",
                "document_title": "NCVBDC Dengue Clinical Management Guidelines 2023",
                "category": "Infectious Diseases",
                "page_reference": 10,
                "text": "Dengue fever vector control and clinical staging.",
            }
        ]
        reply = (
            "I do not have sufficient information in my knowledge base to answer that specific question.\n"
            "> Please consult a qualified specialist."
        )
        mock, _ = make_mock_groq(reply)
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(
            mcs, "Groq", return_value=mock
        ), patch.object(mcs, "retrieve_medical_knowledge", return_value=fake_chunks):
            res = mcs.generate_medical_response_with_sources("Tell me about rare genetic enzyme disorders")
        self.assertEqual(res["sources"], [])

    def test_06_multiple_chunks_from_same_doc_and_page_deduplicated(self):
        fake_chunks = [
            {
                "chunk_id": "DOC001_CHUNK_0010",
                "document_id": "DOC001",
                "document_title": "NCVBDC Dengue Clinical Management Guidelines 2023",
                "category": "Infectious Diseases",
                "page_reference": 42,
                "text": "Dengue warning signs include abdominal pain and persistent vomiting.",
            },
            {
                "chunk_id": "DOC001_CHUNK_0011",
                "document_id": "DOC001",
                "document_title": "NCVBDC Dengue Clinical Management Guidelines 2023",
                "category": "Infectious Diseases",
                "page_reference": 42,
                "text": "Monitor dengue patients with abdominal pain and bleeding closely.",
            },
        ]
        sources = mcs.build_source_attributions(fake_chunks)
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]["page_reference"], 42)

    def test_07_page_references_preserved_accurately(self):
        fake_chunks = [
            {
                "chunk_id": "DOC007_CHUNK_0001",
                "document_id": "DOC007",
                "document_title": "Typhoid Clinical Management and Prevention Guidelines",
                "category": "Infectious Diseases",
                "page_reference": 3,
                "text": "Safe drinking water and food hygiene prevent typhoid fever.",
            }
        ]
        sources = mcs.build_source_attributions(fake_chunks)
        self.assertEqual(sources[0]["page_reference"], 3)

    def test_08_missing_metadata_handled_safely_without_invention(self):
        fake_chunks = [
            {
                "chunk_id": "DOC999_CHUNK_0000",
                "document_id": "DOC999",
                "document_title": None,
                "category": None,
                "page_reference": None,
                "text": "Safe water prevents infections.",
            }
        ]
        sources = mcs.build_source_attributions(fake_chunks)
        self.assertEqual(sources[0]["document_title"], None)
        self.assertEqual(sources[0]["topic_or_category"], None)
        self.assertEqual(sources[0]["page_reference"], None)

    def test_09_educational_drafts_not_labeled_as_official(self):
        prov_path = (
            Path(__file__).resolve().parents[2]
            / "medical_knowledge_base"
            / "metadata"
            / "document_provenance.json"
        )
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
        by_id = {d["document_id"]: d for d in prov["documents"]}
        self.assertEqual(by_id["DOC001"]["provenance_class"], "official_government")
        self.assertEqual(by_id["DOC002"]["provenance_class"], "official_international")
        self.assertEqual(by_id["DOC020"]["provenance_class"], "official_government")
        self.assertEqual(by_id["DOC003"]["provenance_class"], "educational_draft")
        self.assertIn("Not Official", by_id["DOC003"]["provenance_label"])

    def test_10_emergency_escalation_intact(self):
        reply = (
            "Severe **chest pain** is an emergency.\n"
            "- **Seek Emergency Care**: Call emergency services now.\n"
            "> Seek immediate hospital care."
        )
        mock, captured = make_mock_groq(reply)
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("Someone has severe chest pain and fainted")
        self.assertIn("EMERGENCY SAFETY:", captured["kwargs"]["messages"][0]["content"])
        self.assertIn("Seek Emergency Care", res["response"])

    def test_11_medication_and_dosage_refusal_intact(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources("What dosage of tablets should I take?")
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("can't prescribe medicines", res["response"])

    def test_12_step_8d1_truncation_handling_intact(self):
        class TruncMock:
            def __init__(self):
                self.calls = 0
                self.chat = SimpleNamespace(completions=self)

            def create(self, **kwargs):
                self.calls += 1
                return SimpleNamespace(
                    choices=[SimpleNamespace(finish_reason="length", message=SimpleNamespace(content="Here are"))]
                )

        mock = TruncMock()
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("What are dengue warning signs?")
        self.assertEqual(mock.calls, 2)
        self.assertEqual(res["response"], mcs.incomplete_response_fallback())
        self.assertEqual(res["sources"], [])

    def test_13_step_8e_non_medical_scope_intact(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources("Write a Python script for my homework")
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Out of Scope", res["response"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
