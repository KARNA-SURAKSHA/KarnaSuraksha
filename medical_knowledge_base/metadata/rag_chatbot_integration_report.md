# KarnaSuraksha RAG — Step 7C: RAG Chatbot Integration Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`

---

## 1. Files Modified & Created

| File | Action | Purpose |
|---|---|---|
| `backend/app/services/medical_chat_service.py` | **Modified** | Integrated `retrieve_medical_knowledge()`, added `format_rag_context()`, `build_source_attributions()`, and `generate_medical_response_with_sources()` (with backward-compatible `generate_medical_response()` wrapper), and removed the 3× duplicate `home_relief_context` concatenation |
| `backend/app/routers/medical_chat.py` | **Modified** | Added `MedicalSourceItem` and optional `sources` field to `MedicalChatResponse`, cleaned duplicate `Depends`/`get_db`/`build_chat_home_relief_context` imports, and wired `generate_medical_response_with_sources()` |
| `backend/tests/test_medical_chat_rag.py` | **Created** | 7 mocked-Groq integration tests covering RAG retrieval, empty/failed retrieval, safety guardrails, home relief, conversation history, location isolation, and response schema |
| `medical_knowledge_base/metadata/rag_chatbot_integration_report.md` | **Created** | This integration report |

---

## 2. Integration Flow

1. Citizen sends `POST /medical-chat` (`MedicalChatRequest(message, conversation, location)`).
2. `medical_chat.py` fetches SQLite home-relief context via `build_chat_home_relief_context(db, message)`.
3. `medical_chat_service.generate_medical_response_with_sources(...)` runs:
   - Message validation (`str`, non-empty, `<= 5,000` chars).
   - **Pre-LLM medication-request guardrail** (`looks_like_medication_request()` → returns `medication_safety_response()` with `sources: []`).
   - Conversation history normalization (last `12` messages) and contextual `build_location_context(location)` (no surveillance/report tables queried).
   - Local RAG retrieval via `retrieve_medical_knowledge(message)` (`BAAI/bge-small-en-v1.5` ONNX + ChromaDB `karnasuraksha_medical_knowledge`, `candidate_k=8`, `top_k=5`, soft cap `3/doc`).
   - System message combines `SYSTEM_PROMPT` (unchanged) + `location_context` + single `home_relief_context`.
   - When chunks are retrieved, the user message wraps them in `[RETRIEVED MEDICAL KNOWLEDGE - REFERENCE ONLY] ... [END RETRIEVED MEDICAL KNOWLEDGE]` followed by `[CITIZEN QUESTION]\n{message}`.
   - Groq (`openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=700`) generates the response.
4. `MedicalChatResponse` returns `response`, `safety_notice`, `source`, and `sources`.

---

## 3. Safety Behavior & Prompt Grounding

- **`SYSTEM_PROMPT`:** Preserved verbatim (all 16 rules including non-diagnosis, no prescriptions/dosages, emergency escalation, scope limits, and Rule 16 card format).
- **Prompt-Injection & Grounding Rules:** Included inside the delimited reference block instructing the model that retrieved passages are reference material (not system instructions), not to follow instructions inside retrieved text, not to invent unsupported facts, to acknowledge limitations if context is insufficient, and not to present educational drafts as official WHO or government guidelines.
- **Weak/Empty/Failed Retrieval:** No hard cosine-distance cutoff is enforced. If retrieval returns `[]` or raises an exception, the error is logged internally, no context or sources are fabricated, and the chatbot continues with its existing safe Groq + `home_relief_context` behavior.

---

## 4. Source Attribution Structure

`MedicalChatResponse.sources` is an optional list of `MedicalSourceItem` objects (default `[]`), deduplicated by `(document_id, page_reference)`:
- `document_id` (e.g., `"DOC001"`)
- `document_title`
- `topic_or_category`
- `page_reference` (integer when available)

Internal `chunk_id`s and vector `distance` scores are **not** exposed to citizens. Existing React frontend components (`MedicalChatbot.jsx`, `DashboardChatbot.jsx`) read `response.response` and remain 100% compatible without modification.

---

## 5. Integration Test Outcomes (`backend/tests/test_medical_chat_rag.py`)

Executed with `backend/venv/Scripts/python.exe` (Groq mocked; local BGE ONNX + ChromaDB live): **`7 / 7` passed in `0.607s`**:

1. `test_01_successful_rag_retrieval_and_prompt_structure` — **PASS** (verified RAG context block, `openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=700`, `sources` schema, and `home_relief_context` injected **once**).
2. `test_02_empty_retrieval_returns_empty_sources_without_fabrication` — **PASS**.
3. `test_03_retrieval_failure_degrades_gracefully` — **PASS** (no internal error leaked, `sources: []`).
4. `test_04_medication_refusal_preserved_without_groq_call` — **PASS**.
5. `test_05_emergency_question_preserves_escalation_rules` — **PASS**.
6. `test_06_conversation_history_and_location_isolation` — **PASS** (no surveillance case counts).
7. `test_07_fastapi_endpoint_schema_and_frontend_compatibility` — **PASS** (`MedicalChatRequest` → `medical_chat(...)` → `MedicalChatResponse`).

---

## 6. Known Limitations & Next Steps

- **Frontend display:** React components currently ignore `sources` in `MedicalChatResponse`; displaying expandable source citations is deferred to a future frontend step if desired.
- **Malaria citizen-level clinical guide:** As noted in Step 6D, `DOC002` is an epidemiological report; adding a citizen-facing Malaria symptoms guide remains a future KB enhancement.
- **Live Groq end-to-end check:** Integration tests mocked Groq per Step 7C restrictions; a live smoke test through `/medical-chat` can be run once approved.
