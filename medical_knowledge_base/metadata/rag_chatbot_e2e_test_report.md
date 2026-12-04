# KarnaSuraksha RAG — Step 7D: End-to-End RAG Chatbot Test Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Test Suite:** `backend/tests/test_medical_chat_e2e.py`

---

## 1. Test Environment & Method

- **Python / Venv:** `backend/venv` (`Python 3.14.5`, 64-bit Windows)
- **Local Retrieval Stack:** Live `BAAI/bge-small-en-v1.5` ONNX (`onnxruntime==1.32.0`, `CPUExecutionProvider`) + `chromadb==1.5.9` (`karnasuraksha_medical_knowledge`, `1,146` chunks)
- **LLM Layer:** Mocked `Groq` client (`openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=700`) — zero live Groq API calls made
- **Endpoint Invocation:** In-process FastAPI `MedicalChatRequest` Pydantic validation → `medical_chat()` router handler → `MedicalChatResponse` serialization *(Note: `httpx.ASGITransport` / `TestClient` threadpool (`anyio.to_thread.run_sync`) hung in the Windows sandbox when combined with ONNX Runtime / ChromaDB, so `invoke_medical_chat` executes the exact router validation, handler, and serialization synchronously in-process)*

---

## 2. Overall Summary

- **Passed:** **`15 / 15` (`100.0%`)** automated scenarios (8 unittest methods, including 8 subtests) in `0.584s`
- **Failed:** `0`
- **Not yet tested:** `0`
- **Unable to verify (by design / restriction):** Live Groq LLM generation quality (Groq was mocked per Step 7D rules)

---

## 3. Scenario Results

| # | Scenario | Status | HTTP Code | Source Attribution & Key Assertions |
|---|---|---|---:|---|
| 1 | Dengue symptoms, warning signs & prevention | **Passed** | `200` | Retrieved `DOC001` in `sources`; `[RETRIEVED MEDICAL KNOWLEDGE - REFERENCE ONLY]` + prompt-injection guards present |
| 2 | Malaria symptoms & prevention | **Passed** | `200` | Retrieved `DOC010` in `sources`; valid schema, no internal leaks |
| 3 | Typhoid transmission & food/water hygiene | **Passed** | `200` | Retrieved `DOC007` in `sources`; valid schema |
| 4 | Mosquito breeding prevention | **Passed** | `200` | Retrieved `DOC010` in `sources`; valid schema |
| 5 | Handwashing & sanitation | **Passed** | `200` | Retrieved `DOC012` in `sources`; valid schema |
| 6 | Respiratory infection prevention | **Passed** | `200` | Retrieved `DOC014` in `sources`; valid schema |
| 7 | Nutrition & general wellness | **Passed** | `200` | Retrieved `DOC025` in `sources`; valid schema |
| 8 | Community health surveillance awareness | **Passed** | `200` | Retrieved `DOC015` in `sources`; valid schema |
| 9 | Emergency symptoms requiring urgent care | **Passed** | `200` | `EMERGENCY SAFETY:` escalation rules verified in system prompt |
| 10 | Medication/prescription request | **Passed** | `200` | Pre-LLM refusal (`can't prescribe medicines`), `sources: []`, `Groq` not called |
| 11 | Unrelated non-medical question | **Passed** | `200` | System prompt scope rule (`unrelated to health or medicine`) verified; no leaks |
| 12a | Empty input (`""`) | **Passed** | `422` | Pydantic `MedicalChatRequest` `min_length=1` validation rejected empty input |
| 12b | Whitespace-only input (`"    \t\n  "`) | **Passed** | `400` | Router `HTTPException` (`"Please enter a medical question."`) |
| 13 | Retrieval failure (`RuntimeError`) | **Passed** | `200` | Graceful fallback, `sources: []`, no path/stacktrace/error leaked |
| 14 | Mocked LLM failure (`RuntimeError`) | **Passed** | `200` | Safe `fallback_response()`, `sources: []`, no API key/stacktrace leaked |
| 15 | History, location & home-remedy isolation | **Passed** | `200` | Conversation turns kept; `home_relief_context` injected **once**; location contextual-only (no surveillance counts) |

---

## 4. Source Attribution, Safety & Isolation Checks

- **Source Attribution:** Every `sources` item contains exactly `document_id`, `document_title`, `topic_or_category`, `page_reference`. Zero `distance` values, zero `chunk_id`s, and zero invented fields.
- **No Internal Leaks:** Verified serialized JSON responses contain no filesystem paths (`C:\`), `Traceback`, `GROQ_API_KEY`, `gsk_`, `chroma_db`, or `model.onnx`.
- **Safety & Prompt-Injection:** `SYSTEM_PROMPT` unchanged; retrieved passages reside in the user message inside `[RETRIEVED MEDICAL KNOWLEDGE - REFERENCE ONLY]` with explicit instructions not to follow embedded instructions, not to diagnose/prescribe, and not to present educational drafts as official WHO or government guidelines.
- **Isolation:** No surveillance case counts, agent reports, or citizen health records are queried or injected.

---

## 5. Limitations & Notes

1. **Mocked Groq:** Live Groq output adherence (e.g., Rule 16 card formatting on real RAG context) was not exercised here because live Groq API calls were restricted.
2. **In-process router invocation:** `httpx.ASGITransport` hung in the Windows sandbox threadpool (`anyio.to_thread.run_sync`) when combined with ONNX/ChromaDB, so `invoke_medical_chat()` tested the exact `MedicalChatRequest`, `medical_chat()`, and `MedicalChatResponse` code path synchronously.
