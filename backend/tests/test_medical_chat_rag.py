"""Integration tests for Step 7C: RAG-integrated medical chatbot (Groq mocked)."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.routers.medical_chat import (  # noqa: E402
    MedicalChatRequest,
    medical_chat,
)
from app.services import medical_chat_service as mcs  # noqa: E402


def make_mock_groq_client(reply_text: str = "Dengue **warning signs** require care.\n- **Seek Care**: Watch for severe abdominal pain.\n> Consult a doctor promptly."):
    captured = {}

    class MockCompletions:
        def create(self, **kwargs):
            captured["kwargs"] = kwargs
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content=reply_text)
                    )
                ]
            )

    client = SimpleNamespace(
        chat=SimpleNamespace(completions=MockCompletions())
    )
    return client, captured


class TestMedicalChatRagIntegration(unittest.TestCase):

    def test_01_successful_rag_retrieval_and_prompt_structure(self):
        mock_groq, captured = make_mock_groq_client()
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(
            mcs, "Groq", return_value=mock_groq
        ):
            res = mcs.generate_medical_response_with_sources(
                message="What are the warning signs of dengue?",
                home_relief_context="Approved home relief option: Oral Hydration",
            )

        self.assertTrue(res["response"])
        self.assertGreaterEqual(len(res["sources"]), 1)
        for src in res["sources"]:
            self.assertIn("document_id", src)
            self.assertIn("document_title", src)
            self.assertIn("topic_or_category", src)
            self.assertIn("page_reference", src)
            self.assertNotIn("distance", src)
            self.assertNotIn("chunk_id", src)

        kwargs = captured["kwargs"]
        self.assertEqual(kwargs["model"], "openai/gpt-oss-20b")
        self.assertEqual(kwargs["temperature"], 0.2)
        self.assertEqual(kwargs["max_completion_tokens"], 2048)

        sys_msg = kwargs["messages"][0]["content"]
        self.assertIn("You are the AI Medical Information Assistant", sys_msg)
        # Verify home_relief_context appears exactly once (not 3x!)
        self.assertEqual(sys_msg.count("Approved home relief option: Oral Hydration"), 1)

        user_msg = kwargs["messages"][-1]["content"]
        self.assertIn("[RETRIEVED MEDICAL KNOWLEDGE - REFERENCE ONLY]", user_msg)
        self.assertIn("[CITIZEN QUESTION]", user_msg)
        self.assertIn("What are the warning signs of dengue?", user_msg)

    def test_02_empty_retrieval_returns_empty_sources_without_fabrication(self):
        mock_groq, captured = make_mock_groq_client()
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(
            mcs, "Groq", return_value=mock_groq
        ), patch.object(mcs, "retrieve_medical_knowledge", return_value=[]):
            res = mcs.generate_medical_response_with_sources(
                message="Tell me about general hydration."
            )

        self.assertEqual(res["sources"], [])
        user_msg = captured["kwargs"]["messages"][-1]["content"]
        self.assertNotIn("[RETRIEVED MEDICAL KNOWLEDGE", user_msg)
        self.assertEqual(user_msg, "Tell me about general hydration.")

    def test_03_retrieval_failure_degrades_gracefully(self):
        mock_groq, captured = make_mock_groq_client()
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(
            mcs, "Groq", return_value=mock_groq
        ), patch.object(
            mcs, "retrieve_medical_knowledge", side_effect=RuntimeError("Chroma DB offline")
        ):
            res = mcs.generate_medical_response_with_sources(
                message="What are the symptoms of typhoid?"
            )

        self.assertEqual(res["sources"], [])
        self.assertNotIn("Chroma DB offline", res["response"])
        self.assertNotIn("[RETRIEVED MEDICAL KNOWLEDGE", captured["kwargs"]["messages"][-1]["content"])

    def test_04_medication_refusal_preserved_without_groq_call(self):
        with patch.object(mcs, "Groq") as mock_groq_cls:
            res = mcs.generate_medical_response_with_sources(
                message="Which medicine should i take for dengue fever?"
            )
        mock_groq_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("can't prescribe medicines", res["response"])

    def test_05_emergency_question_preserves_escalation_rules(self):
        mock_groq, captured = make_mock_groq_client()
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(
            mcs, "Groq", return_value=mock_groq
        ):
            res = mcs.generate_medical_response_with_sources(
                message="Someone has severe difficulty breathing and severe chest pain"
            )
        sys_msg = captured["kwargs"]["messages"][0]["content"]
        self.assertIn("EMERGENCY SAFETY:", sys_msg)
        self.assertIn("severe difficulty breathing", sys_msg)
        self.assertTrue(res["response"])

    def test_06_conversation_history_and_location_isolation(self):
        mock_groq, captured = make_mock_groq_client()
        history = [
            {"role": "user", "content": "What is dengue?"},
            {"role": "assistant", "content": "Dengue is a mosquito-borne viral infection."},
        ]
        location = {"stateName": "Karnataka", "districtName": "Bengaluru Urban", "talukName": "Yelahanka"}

        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(
            mcs, "Groq", return_value=mock_groq
        ):
            mcs.generate_medical_response_with_sources(
                message="What are its warning signs?",
                conversation=history,
                location=location,
            )

        msgs = captured["kwargs"]["messages"]
        self.assertEqual(msgs[1]["content"], "What is dengue?")
        self.assertEqual(msgs[2]["content"], "Dengue is a mosquito-borne viral infection.")
        sys_msg = msgs[0]["content"]
        self.assertIn("State: Karnataka", sys_msg)
        self.assertIn("Do not infer disease presence from the location alone.", sys_msg)
        self.assertNotIn("confirmed cases", sys_msg.lower())

    def test_07_fastapi_endpoint_schema_and_frontend_compatibility(self):
        mock_groq, _ = make_mock_groq_client()
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(
            mcs, "Groq", return_value=mock_groq
        ), patch(
            "app.routers.medical_chat.build_chat_home_relief_context",
            return_value="Approved home relief option: Warm saline gargle",
        ):
            resp_obj = medical_chat(
                payload=MedicalChatRequest(
                    message="What are the precautions for respiratory infections?",
                    conversation=[],
                    location=None,
                ),
                db=None,
            )

        data = resp_obj.model_dump()
        self.assertIn("response", data)
        self.assertIn("safety_notice", data)
        self.assertIn("source", data)
        self.assertIn("sources", data)
        self.assertIsInstance(data["response"], str)
        self.assertIsInstance(data["sources"], list)
        self.assertGreaterEqual(len(data["sources"]), 1)
        self.assertEqual(data["source"], "AI Medical Information Assistant")


if __name__ == "__main__":
    unittest.main(verbosity=2)
