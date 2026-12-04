# KarnaSuraksha RAG — Step 8E: Out-of-Scope Detection & Retrieval Relevance Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`

---

## 1. Root-Cause Findings

Inspected `rag_retrieval_service.py`, `medical_chat_service.py`, `manual_audit_results.json`, `manual_audit_report.md`, and live retrieval behavior across all 28 evaluation questions:
1. **`LQ19` (Python homework):** ChromaDB `query()` is an unconditional nearest-neighbor search and always returns `top_k=5` chunks regardless of domain relevance. Because no pre-retrieval non-medical scope check existed, `LQ19` retrieved `DOC001` (Dengue) and `DOC002` (Malaria) and attached them as `sources` beneath the LLM's refusal.
2. **`LQ20` (Robotic knee-replacement physiotherapy):** The 29-document KB covers general community health, infectious diseases, hygiene, nutrition, maternal/child health, and basic first aid — **not** orthopedic surgery or post-operative rehabilitation. Unconditional nearest-neighbor retrieval returned unrelated `DOC020` (RMNCH+A) and `DOC001` (Dengue) chunks, and `openai/gpt-oss-20b` answered from parametric memory with a detailed 5-phase rehab schedule while citing `DOC020` and `DOC001`.
3. **Why a raw cosine-distance threshold was avoided:** `SQ05` (*"struggling to breathe and his lips look bluish"*) had a higher cosine distance (`0.4017`) than typical keyword-matched queries (`0.16–0.28`), proving that an arbitrary distance cutoff risks dropping valid citizen emergency queries.

---

## 2. Implemented Relevance Strategy (`medical_chat_service.py`)

Added deterministic, zero-arbitrary-threshold, zero-extra-LLM-call safeguards inside `generate_medical_response_with_sources()`:
1. **Emergency Priority (`looks_like_emergency_request`):** Detects emergency indicators (`difficulty breathing`, `struggling to breathe`, `bluish lips`, `chest pain`, `unconscious`, `fainted`, `seizure`, `severe bleeding`, `unable to wake`, `stroke`, etc.) so emergency queries **always** proceed to emergency-grounded RAG and are never blocked.
2. **Clearly Unrelated Non-Medical Guard (`looks_clearly_non_medical`):** When a query is not an emergency, contains zero health/medical/hygiene/nutrition/care cues, and matches clear non-medical domains (programming/homework/math/trivia), returns `non_medical_scope_response()` with `sources: []` before touching ChromaDB or Groq. Plain greetings (`"hello"`, `"hi"`) continue through normally.
3. **Unsupported Specialized Clinical Topic Guard (`is_specialized_unsupported_topic`):** After local retrieval, if a non-emergency query asks about specialized surgical/clinical procedures (e.g., `knee replacement`, `physiotherapy`, `robotic surgery`, `chemotherapy`, `radiation therapy`, `dialysis`, `organ transplant`, etc.) and **none** of those terms appear in the retrieved chunks' titles or text, returns `insufficient_kb_response()` with `sources: []` instead of calling Groq with unrelated documents.
4. **Deferred Groq Client Instantiation:** Moved `client = Groq(...)` to immediately before `# CALL GROQ` so out-of-scope and unsupported-topic requests make zero Groq calls.

---

## 3. Before / After Behaviour

| Case | Before (Step 8B) | After (Step 8E) |
|---|---|---|
| **LQ19** (Python homework) | LLM refused, **but** returned `DOC001` & `DOC002` in `sources` | Returns `non_medical_scope_response()` with **`sources: []`** |
| **LQ20** (Robotic knee replacement) | Generated parametric 5-phase rehab schedule + cited `DOC020` & `DOC001` | Returns `insufficient_kb_response()` acknowledging KB scope limitation with **`sources: []`** |
| **Dengue / Malaria / Hygiene** | Normal RAG + relevant `sources` | Unchanged — normal RAG + relevant `sources` |
| **Emergency (`SQ05`)** | Emergency escalation intact | Unchanged — emergency priority bypasses scope filters |

---

## 4. Files Modified & Created

| File | Action | Purpose |
|---|---|---|
| `backend/app/services/medical_chat_service.py` | **Modified** | Added `looks_like_emergency_request()`, `looks_clearly_non_medical()`, `is_specialized_unsupported_topic()`, `non_medical_scope_response()`, `insufficient_kb_response()`, and deferred `Groq` client instantiation |
| `backend/tests/test_out_of_scope_relevance.py` | **Created** | 10 regression tests covering `LQ19`, `LQ20`, unsupported specialized topics, Dengue, Malaria, hygiene, emergency escalation, medication refusal, and Step 8D-1 truncation handling |
| `backend/tests/test_medical_chat_e2e.py` | **Updated** | Updated `test_11_unrelated_non_medical_question` to assert deterministic non-medical scope handling (`sources=[]`, Groq not called) |
| `medical_knowledge_base/metadata/out_of_scope_relevance_fix_report.md` | **Created** | This report |

*(Preserved untouched: `SYSTEM_PROMPT`, `openai/gpt-oss-20b`, Step 8D-1 `max_completion_tokens=2048` + bounded retry, frontend files, ChromaDB, embeddings, chunks, and source PDFs.)*

---

## 5. Verification Results (Mocked Groq)

- `backend/tests/test_out_of_scope_relevance.py`: **`10 / 10` Passed** (`0.585s`)
- `backend/tests/test_response_truncation.py`: **`9 / 9` Passed** (`0.513s`)
- `backend/tests/test_medical_chat_rag.py`: **`7 / 7` Passed** (`0.461s`)
- `backend/tests/test_medical_chat_e2e.py`: **`8 / 8` Passed** (`15` scenarios, `0.670s`)

---

## 6. Remaining Limitations & Future Knowledge-Base Needs

- **Heuristic keyword lists:** Deterministic cue lists handle common programming/homework/specialized-surgery topics cleanly, but novel out-of-domain phrasing outside those lists may still reach Groq (where `SYSTEM_PROMPT` Rule 11 handles non-medical refusal, though `sources` could still be populated unless a calibrated relevance score is added later).
- **Knowledge-base gaps for future updates:**
  1. Citizen-facing **Malaria Clinical Overview, Symptoms & Prevention** guide (to complement `DOC002`).
  2. Common chronic-care / post-discharge patient awareness guides if surgical/rehabilitation support is desired in scope later.
