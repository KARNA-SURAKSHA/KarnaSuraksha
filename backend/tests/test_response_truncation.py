"""Regression tests for Step 8D-1: Response Truncation & Finish-Reason Handling."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services import medical_chat_service as mcs  # noqa: E402


class MockSequenceGroq:
    def __init__(self, responses):
        self.calls = []
        self._responses = list(responses)
        self.chat = SimpleNamespace(completions=self)

    def create(self, **kwargs):
        self.calls.append(kwargs)
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        text, finish_reason = item
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    finish_reason=finish_reason,
                    message=SimpleNamespace(content=text),
                )
            ]
        )


class TestResponseTruncationFix(unittest.TestCase):
    def test_01_normal_short_response_single_call(self):
        mock = MockSequenceGroq([("Water safety prevents **Typhoid**.\n- **Boil Water**: Boil before drinking.\n> Seek care if fever persists.", "stop")])
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("How can typhoid be prevented?")
        self.assertEqual(len(mock.calls), 1)
        self.assertEqual(mock.calls[0]["max_completion_tokens"], 2048)
        self.assertNotIn("cut short due to length limits", res["response"])
        self.assertGreaterEqual(len(res["sources"]), 1)

    def test_02_longer_complete_response(self):
        long_text = (
            "Preventing **Non-communicable diseases** involves daily habits.\n\n"
            + "\n".join(f"- **Habit {i}**: Maintain balanced routines and regular screening." for i in range(1, 7))
            + "\n\n> Consult a healthcare provider for routine checkups."
        )
        mock = MockSequenceGroq([(long_text, "stop")])
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("How can lifestyle diseases be prevented?")
        self.assertEqual(len(mock.calls), 1)
        self.assertEqual(res["response"], long_text)
        self.assertNotIn("cut short due to length limits", res["response"])

    def test_03_length_terminated_recovers_on_bounded_retry(self):
        mock = MockSequenceGroq([
            ("Here are the warning signs", "length"),
            ("Emergency **Warning Signs** need immediate care.\n- **Seek Emergency Care**: Go to hospital for breathing trouble.\n> Do not delay urgent care.", "stop"),
        ])
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("What warning signs mean rush to hospital?")
        self.assertEqual(len(mock.calls), 2)
        self.assertEqual(mock.calls[0]["max_completion_tokens"], 2048)
        self.assertEqual(mock.calls[1]["max_completion_tokens"], 3072)
        self.assertNotIn("Here are the warning signs\n", res["response"])
        self.assertIn("Seek Emergency Care", res["response"])
        self.assertGreaterEqual(len(res["sources"]), 1)

    def test_04a_short_stub_still_truncated_returns_safe_incomplete_fallback(self):
        mock = MockSequenceGroq([
            ("Here are the warning signs", "length"),
            ("Here are the warning signs", "length"),
        ])
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("What warning signs mean rush to hospital?")
        self.assertEqual(len(mock.calls), 2)
        self.assertEqual(res["response"], mcs.incomplete_response_fallback())
        self.assertEqual(res["sources"], [])

    def test_04b_longer_partial_still_truncated_is_explicitly_marked(self):
        partial = "Before and during the monsoon, communities should prevent **mosquito-borne diseases**.\n- **Remove Stagnant Water**: Clear puddles and drains.\n- **Cover Storage**: Seal tanks."
        mock = MockSequenceGroq([
            (partial, "length"),
            (partial, "length"),
        ])
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("What precautions should communities take in monsoon?")
        self.assertEqual(len(mock.calls), 2)
        self.assertIn("cut short due to length limits", res["response"])
        self.assertGreaterEqual(len(res["sources"]), 1)

    def test_05_emergency_question_preserves_escalation(self):
        mock = MockSequenceGroq([("Severe **breathing difficulty** is an emergency.\n- **Seek Emergency Care**: Call emergency services immediately.\n> Go to the nearest hospital.", "stop")])
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("Someone has severe difficulty breathing right now")
        self.assertIn("EMERGENCY SAFETY:", mock.calls[0]["messages"][0]["content"])
        self.assertIn("Seek Emergency Care", res["response"])

    def test_06_medication_and_dosage_refusal_unchanged(self):
        with patch.object(mcs, "Groq") as mock_cls:
            res = mcs.generate_medical_response_with_sources("What dosage of antibiotic tablets should I take?")
        mock_cls.assert_not_called()
        self.assertEqual(res["sources"], [])
        self.assertIn("can't prescribe medicines", res["response"])

    def test_07_source_metadata_preserved(self):
        mock = MockSequenceGroq([("**Dengue** warning signs need monitoring.\n- **Warning Signs**: Abdominal pain.\n> Seek care promptly.", "stop")])
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("What are the warning signs of dengue?")
        self.assertTrue(any(s["document_id"] == "DOC001" for s in res["sources"]))

    def test_08_groq_api_failure_safe_fallback(self):
        mock = MockSequenceGroq([RuntimeError("Groq service unavailable")])
        with patch.object(mcs, "GROQ_API_KEY", "test-key"), patch.object(mcs, "Groq", return_value=mock):
            res = mcs.generate_medical_response_with_sources("What causes typhoid?")
        self.assertEqual(res["response"], mcs.fallback_response())
        self.assertEqual(res["sources"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
