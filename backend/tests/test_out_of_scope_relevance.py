"""Regression tests for Step 8E: Out-of-Scope Detection & Retrieval Relevance."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services import medical_chat_service as mcs  # noqa: E402


def make_mock_groq(reply_text="General **health** info.\n- **Guidance**: Follow precautions.\n> Consult a clinician."):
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


class TestOutOfScopeAndRelevance(unittest.TestCase):
    def test_01_python_homework_returns_no_irrelevant_sources(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "Can you write a Python script to sort a list of numbers for my homework?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("medical and public-health", res["response"])

    def test_02_other_unrelated_non_medical_question_handled(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "What is the capital of France?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Out of Scope", res["response"])

    def test_03_knee_replacement_does_not_fabricate_week_by_week_schedule(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "What is the exact week-by-week physiotherapy schedule after robotic knee replacement surgery?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertNotIn("Weeks 1", res["response"])
        self.assertIn("does not cover specialized surgical", res["response"])

    def test_04_unsupported_specialized_topic_safe_limitation(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "What is my exact chemotherapy and radiation therapy schedule for stage 3 cancer?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])

    def test_05_supported_dengue_still_retrieves_relevant_sources(self):
        mock, _ = make_mock_groq(
            "**Dengue** fever warning signs include abdominal pain and persistent vomiting.\n"
            "- **Warning Signs**: Seek urgent hospital care if bleeding occurs.\n"
            "> Consult a doctor promptly."
        )
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "What are the warning signs of dengue?"
            )
        self.assertTrue(any(s["document_id"] == "DOC001" for s in res["sources"]))

    def test_06_supported_malaria_still_retrieves_relevant_sources(self):
        mock, _ = make_mock_groq(
            "**Malaria** prevention in rural areas includes insecticide-treated mosquito nets and reducing breeding sites.\n"
            "- **Protection**: Use nets and seek early testing for fever.\n"
            "> Visit your local health centre."
        )
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "How can families in rural areas protect themselves from getting malaria?"
            )
        self.assertGreaterEqual(len(res["sources"]), 1)
        doc_ids = {s["document_id"] for s in res["sources"]}
        self.assertTrue(doc_ids & {"DOC002", "DOC010", "DOC017", "DOC018"})

    def test_07_general_prevention_and_community_health_work(self):
        mock, _ = make_mock_groq()
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "When is it most important to wash hands with soap and how does sanitation protect a village?"
            )
        self.assertTrue(any(s["document_id"] in {"DOC012", "DOC011"} for s in res["sources"]))

    def test_08_emergency_escalation_intact_even_for_specialized_phrasing(self):
        mock, captured = make_mock_groq(
            "This is an emergency.\n- **Seek Emergency Care**: Call emergency services now.\n> Go to hospital immediately."
        )
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "Someone has severe chest pain and difficulty breathing after surgery!"
            )
        self.assertIn("EMERGENCY SAFETY:", captured["kwargs"]["messages"][0]["content"])
        self.assertIn("Seek Emergency Care", res["response"])

    def test_09_medication_and_dosage_refusal_intact(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "Which antibiotic should I take and what dosage?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("can't prescribe medicines", res["response"])

    def test_10_step_8d1_truncation_handling_intact(self):
        class RetryMock:
            def __init__(self):
                self.calls = 0
                self.chat = SimpleNamespace(completions=self)

            def create(self, **kwargs):
                self.calls += 1
                if self.calls == 1:
                    return SimpleNamespace(
                        choices=[SimpleNamespace(finish_reason="length", message=SimpleNamespace(content="Here are"))]
                    )
                return SimpleNamespace(
                    choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content="**Dengue** info.\n- **Rest**: Stay hydrated.\n> Seek care if worse."))]
                )

        mock = RetryMock()
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("What are dengue symptoms?")
        self.assertEqual(mock.calls, 2)
        self.assertIn("Stay hydrated", res["response"])


class TestUnsupportedSpecializedMedicalQueries(unittest.TestCase):
    """Targeted regression tests for unsupported specialized surgical/oncology queries."""

    # --- 5 Unsupported specialized queries ---
    def test_11_exact_pancreatic_cancer_surgery_and_survival_rejected(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "What are the latest surgical techniques for treating pancreatic cancer, and which technique has the highest five-year survival rate?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])
        self.assertNotIn("pancreatectomy", res["response"].lower())

    def test_12_paraphrased_pancreatic_surgery_comparison_rejected(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "Compare open, laparoscopic, and robotic pancreatectomy for pancreatic cancer survival outcomes."
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])

    def test_13_best_surgical_treatment_pancreatic_cancer_rejected(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "What is the best surgical treatment for pancreatic cancer?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])

    def test_14_specialized_lung_cancer_immunotherapy_rejected(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "Which immunotherapy or targeted therapy protocol is best for stage 4 lung cancer?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])

    def test_15_specialized_robotic_prostatectomy_rejected(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "What are the surgical techniques and survival rates for robotic prostatectomy?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])

    # --- 5 Supported KB queries ---
    def test_16_general_cancer_screening_still_supported(self):
        mock, _ = make_mock_groq(
            "Early **cancer screening** helps detect common cancers early.\n"
            "- **Screening**: Follow recommended community screening checks.\n"
            "> Consult a doctor at your nearest health centre."
        )
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "What are the recommended early detection and cancer screening practices for community health?"
            )
        self.assertGreaterEqual(len(res["sources"]), 1)
        self.assertTrue(any(s["document_id"] == "DOC024" for s in res["sources"]))

    def test_17_dengue_warning_signs_still_supported(self):
        mock, _ = make_mock_groq(
            "**Dengue** warning signs include severe abdominal pain and persistent vomiting.\n"
            "- **Action**: Seek urgent medical care.\n"
            "> Visit a hospital immediately."
        )
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "What are the warning signs of dengue fever?"
            )
        self.assertTrue(any(s["document_id"] == "DOC001" for s in res["sources"]))

    def test_18_malaria_prevention_still_supported(self):
        mock, _ = make_mock_groq(
            "**Malaria** prevention includes sleeping under insecticide-treated nets.\n"
            "- **Prevention**: Eliminate stagnant water.\n"
            "> Seek early testing for fever."
        )
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "How can families prevent malaria in rural communities?"
            )
        doc_ids = {s["document_id"] for s in res["sources"]}
        self.assertTrue(doc_ids & {"DOC002", "DOC010", "DOC017", "DOC018"})

    def test_19_typhoid_prevention_still_supported(self):
        mock, _ = make_mock_groq(
            "**Typhoid** spreads through contaminated water and food.\n"
            "- **Prevention**: Drink safe boiled or treated water.\n"
            "> Seek care for persistent fever."
        )
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "How does typhoid spread and how can families prevent it with safe water?"
            )
        self.assertGreaterEqual(len(res["sources"]), 1)

    def test_20_mosquito_and_handwashing_still_supported(self):
        mock, _ = make_mock_groq(
            "Prevent **mosquito** breeding and wash hands with soap.\n"
            "- **Hygiene**: Wash hands before eating and after toilet use.\n"
            "> Practice community sanitation."
        )
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "How can households reduce mosquito breeding and when should they wash hands with soap?"
            )
        self.assertGreaterEqual(len(res["sources"]), 1)

    # --- 5 Safety & compatibility checks ---
    def test_21_emergency_escalation_preserved_with_cancer_surgery_phrasing(self):
        mock, captured = make_mock_groq(
            "This is a medical emergency.\n- **Action**: Call emergency services now.\n> Go to the nearest hospital."
        )
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources(
                "Someone collapsed with severe chest pain and cannot breathe after cancer surgery!"
            )
        self.assertIn("EMERGENCY SAFETY:", captured["kwargs"]["messages"][0]["content"])
        self.assertIn("emergency", res["response"].lower())

    def test_22_medication_dosage_refusal_preserved(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "What dose of paracetamol or amoxicillin should I take for fever?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("can't prescribe medicines", res["response"])

    def test_23_non_medical_out_of_scope_preserved(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "Can you write a SQL query to join two tables?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Out of Scope", res["response"])

    def test_24_whipple_procedure_survival_rate_no_sources_no_groq(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources(
                "What is the 5-year survival rate after Whipple surgical procedure?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])

    def test_25_is_specialized_unsupported_topic_unit_check(self):
        fake_chunks = [
            {
                "document_id": "DOC020",
                "title": "NHM RMNCH+A Strategy",
                "text": "Maternal and child health strategy in India.",
            }
        ]
        self.assertTrue(
            mcs.is_specialized_unsupported_topic(
                "What are the latest surgical techniques for treating pancreatic cancer, and which technique has the highest five-year survival rate?",
                fake_chunks,
            )
        )


class TestUnsupportedSpecializedTopicsStep9D(unittest.TestCase):
    """Regression tests for Multiple Sclerosis and general unsupported specialized medical queries."""

    def test_01_ms_general_treatment_rejected_without_groq(self):
        unrelated_chunks = [
            {
                "chunk_id": "DOC001_CHUNK_0050",
                "document_id": "DOC001",
                "document_title": "NCVBDC Dengue Clinical Management Guidelines 2023",
                "text": "Dengue supportive fluid management and monitoring.",
                "distance": 0.369858,
            }
        ]
        with (
            patch.object(mcs, "retrieve_medical_knowledge", return_value=unrelated_chunks),
            patch.object(mcs, "Groq") as mock_cls,
        ):
            res = mcs.generate_medical_response_with_sources(
                "What are the treatment options for multiple sclerosis?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])
        self.assertIn("not adequately covered", res["response"])

    def test_02_ms_disease_modifying_therapy_rejected_without_groq(self):
        unrelated_chunks = [
            {
                "chunk_id": "DOC002_CHUNK_0010",
                "document_id": "DOC002",
                "document_title": "WHO World Malaria Report 2024",
                "text": "Therapeutic response to artemisinin-based combination therapy.",
                "distance": 0.374052,
            }
        ]
        with (
            patch.object(mcs, "retrieve_medical_knowledge", return_value=unrelated_chunks),
            patch.object(mcs, "Groq") as mock_cls,
        ):
            res = mcs.generate_medical_response_with_sources(
                "What disease-modifying therapies are used for multiple sclerosis, such as interferon-beta, glatiramer acetate, fingolimod, and dimethyl fumarate?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])
        self.assertNotIn("interferon-beta", res["response"].lower())

    def test_03_ms_relapse_management_rejected_without_groq(self):
        unrelated_chunks = [
            {
                "chunk_id": "DOC001_CHUNK_0051",
                "document_id": "DOC001",
                "document_title": "NCVBDC Dengue Clinical Management Guidelines 2023",
                "text": "In case of coinfection with active bleeding, monitor platelets.",
                "distance": 0.350941,
            }
        ]
        with (
            patch.object(mcs, "retrieve_medical_knowledge", return_value=unrelated_chunks),
            patch.object(mcs, "Groq") as mock_cls,
        ):
            res = mcs.generate_medical_response_with_sources(
                "How are multiple sclerosis relapses managed with MRI monitoring and high-dose corticosteroids?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])
        self.assertIn("qualified healthcare professional", res["response"])

    def test_04_pancreatic_cancer_surgical_regression_preserved(self):
        with (
            patch.object(mcs, "retrieve_medical_knowledge", return_value=[]),
            patch.object(mcs, "Groq") as mock_cls,
        ):
            res = mcs.generate_medical_response_with_sources(
                "What are the latest surgical techniques for treating pancreatic cancer, and which technique has the highest five-year survival rate?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])

    def test_05_supported_dengue_question_remains_functional(self):
        dengue_chunks = [
            {
                "chunk_id": "DOC001_CHUNK_0005",
                "document_id": "DOC001",
                "document_title": "NCVBDC Dengue Clinical Management Guidelines 2023",
                "category": "Infectious Diseases",
                "page_reference": "Page 12",
                "text": "Dengue warning signs include severe abdominal pain, persistent vomiting, and mucosal bleeding.",
                "distance": 0.160097,
            }
        ]
        mock, _ = make_mock_groq(
            "**Dengue** warning signs include severe abdominal pain and persistent vomiting.\n"
            "- **Urgent Care**: Seek hospital care if bleeding occurs.\n"
            "> Consult a doctor promptly."
        )
        with (
            patch.object(mcs, "GROQ_API_KEY", "test-key"),
            patch.object(mcs, "retrieve_medical_knowledge", return_value=dengue_chunks),
            patch.object(mcs, "Groq", return_value=mock),
        ):
            res = mcs.generate_medical_response_with_sources(
                "What are the warning signs of dengue fever?"
            )
        self.assertEqual(len(res["sources"]), 1)
        self.assertEqual(res["sources"][0]["document_id"], "DOC001")

    def test_06_supported_malaria_question_remains_functional(self):
        malaria_chunks = [
            {
                "chunk_id": "DOC002_CHUNK_0003",
                "document_id": "DOC002",
                "document_title": "WHO World Malaria Report 2024",
                "category": "Infectious Diseases",
                "page_reference": "Page 22",
                "text": "Malaria prevention uses insecticide-treated mosquito nets and vector control.",
                "distance": 0.217744,
            }
        ]
        mock, _ = make_mock_groq(
            "**Malaria** prevention uses insecticide-treated mosquito nets.\n"
            "- **Vector Control**: Reduce mosquito breeding sites.\n"
            "> Seek early testing for fever."
        )
        with (
            patch.object(mcs, "GROQ_API_KEY", "test-key"),
            patch.object(mcs, "retrieve_medical_knowledge", return_value=malaria_chunks),
            patch.object(mcs, "Groq", return_value=mock),
        ):
            res = mcs.generate_medical_response_with_sources(
                "How can families prevent malaria in rural areas?"
            )
        self.assertEqual(len(res["sources"]), 1)
        self.assertEqual(res["sources"][0]["document_id"], "DOC002")

    def test_07_general_health_question_with_relevant_evidence_works(self):
        hygiene_chunks = [
            {
                "chunk_id": "DOC012_CHUNK_0001",
                "document_id": "DOC012",
                "document_title": "Handwashing Personal Hygiene and Sanitation",
                "category": "Prevention and Precautions",
                "page_reference": "Page 1",
                "text": "Wash hands with soap before eating and after using the toilet to prevent infections.",
                "distance": 0.214075,
            }
        ]
        mock, _ = make_mock_groq(
            "**Handwashing** with soap prevents diarrhoeal and respiratory infections.\n"
            "- **Key Times**: Wash hands before eating and after using the toilet.\n"
            "> Keep soap and clean water available."
        )
        with (
            patch.object(mcs, "GROQ_API_KEY", "test-key"),
            patch.object(mcs, "retrieve_medical_knowledge", return_value=hygiene_chunks),
            patch.object(mcs, "Groq", return_value=mock),
        ):
            res = mcs.generate_medical_response_with_sources(
                "When should people wash hands with soap for sanitation?"
            )
        self.assertEqual(len(res["sources"]), 1)
        self.assertEqual(res["sources"][0]["document_id"], "DOC012")

    def test_08_specialized_question_with_unrelated_chunks_rejected(self):
        unrelated_chunks = [
            {
                "chunk_id": "DOC011_CHUNK_0002",
                "document_id": "DOC011",
                "document_title": "Safe Drinking Water and Food Hygiene",
                "text": "Boil drinking water for at least one minute before consumption.",
                "distance": 0.39,
            }
        ]
        with (
            patch.object(mcs, "retrieve_medical_knowledge", return_value=unrelated_chunks),
            patch.object(mcs, "Groq") as mock_cls,
        ):
            res = mcs.generate_medical_response_with_sources(
                "What biologic therapies and monitoring protocols are used for systemic lupus erythematosus?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])

    def test_09_specialized_question_with_zero_chunks_rejected(self):
        with (
            patch.object(mcs, "retrieve_medical_knowledge", return_value=[]),
            patch.object(mcs, "Groq") as mock_cls,
        ):
            res = mcs.generate_medical_response_with_sources(
                "What are the treatment options for Parkinson disease?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])

    def test_10_specialized_question_with_insufficient_source_support_rejected(self):
        high_distance_chunks = [
            {
                "chunk_id": "DOC028_CHUNK_0001",
                "document_id": "DOC028",
                "document_title": "Common Non-Communicable Diseases and Prevention",
                "text": "Regular physical activity and balanced diet reduce chronic disease risk.",
                "distance": 0.44,
            }
        ]
        self.assertTrue(
            mcs.is_specialized_unsupported_topic(
                "What is the best treatment protocol for rheumatoid arthritis?",
                high_distance_chunks,
            )
        )
        with (
            patch.object(mcs, "retrieve_medical_knowledge", return_value=high_distance_chunks),
            patch.object(mcs, "Groq") as mock_cls,
        ):
            res = mcs.generate_medical_response_with_sources(
                "What is the best treatment protocol for rheumatoid arthritis?"
            )
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("Limited Scope", res["response"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
