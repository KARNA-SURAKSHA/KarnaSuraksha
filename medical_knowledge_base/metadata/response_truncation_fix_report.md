# KarnaSuraksha RAG — Step 8D-1: Response Truncation Investigation & Fix Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`

---

## 1. Root Cause & Evidence

### Step 8B Recorded Truncated Cases (`7 / 23` Live LLM Calls = `30.4%`)
Inspected from `live_rag_evaluation_results.json` and `manual_audit_results.json`:
- `LQ07` (`301` chars): ended mid-sentence (`"...fever, cough, and breathing; note"`)
- `LQ08` (`289` chars): ended mid-bullet (`"...flower pots, discarded"`)
- `LQ10` (`606` chars): ended mid-bullet (`"...after toilet use, and before"`)
- `LQ13` (`717` chars): ended mid-bullet (`"...identifying delays"`) without closing line
- `LQ16` (`335` chars): ended mid-heading (`"- **Clean Drain"`)
- `LQ17` (`26` chars): ended after 5 words (`"Here are the warning signs"`)
- `LQ18` (`383` chars): ended mid-bullet (`"- "`)

### Previous Generation Configuration (`medical_chat_service.py`)
- `model = "openai/gpt-oss-20b"`
- `temperature = 0.2`
- `max_tokens = 700`
- `finish_reason` on `response.choices[0]` was **not checked**, so truncated outputs were returned as if complete.
- Groq SDK (`groq==1.7.0`) supports `max_completion_tokens` (recommended for reasoning models like `openai/gpt-oss-20b`, where reasoning tokens share the completion token budget).

---

## 2. Implemented Correction

Modified `backend/app/services/medical_chat_service.py` minimally:
1. Switched from `max_tokens=700` to `max_completion_tokens=2048` (`DEFAULT_MAX_COMPLETION_TOKENS = 2048`) while keeping `openai/gpt-oss-20b`, `temperature=0.2`, `SYSTEM_PROMPT`, and reasoning enabled.
2. Added `finish_reason` inspection on `response.choices[0]`:
   - If `finish_reason == "length"`, performs **at most one** bounded retry with `RETRY_MAX_COMPLETION_TOKENS = 3072`.
   - If the response still finishes with `finish_reason == "length"`:
     - Short stubs (`< 80` chars, like `LQ17`) return `incomplete_response_fallback()` with `sources=[]` rather than serving a broken 5-word fragment.
     - Longer partial responses (`>= 80` chars) append an explicit notice stating the response was cut short due to length limits and advising professional medical consultation.

---

## 3. Files Modified & Created

| File | Action | Purpose |
|---|---|---|
| `backend/app/services/medical_chat_service.py` | **Modified** | `max_completion_tokens=2048`, bounded single retry (`3072`) on `finish_reason == "length"`, and `incomplete_response_fallback()` / truncation notice |
| `backend/tests/test_response_truncation.py` | **Created** | 9 mocked-Groq regression tests covering normal/long responses, `finish_reason="length"` retry recovery, persistent short/long truncation handling, emergency escalation, medication refusal, source metadata, and API failure fallback |
| `backend/tests/test_medical_chat_rag.py` | **Updated** | Updated `test_01` assertion from `max_tokens == 700` to `max_completion_tokens == 2048` |
| `medical_knowledge_base/metadata/response_truncation_fix_report.md` | **Created** | This report |

*(No frontend files, `SYSTEM_PROMPT`, ChromaDB records, embeddings, or chunks were modified.)*

---

## 4. Verification & Test Results (Groq Mocked)

| Test Suite | Result | Time |
|---|---|---:|
| `backend/tests/test_response_truncation.py` | **`9 / 9` Passed** | `0.816s` |
| `backend/tests/test_medical_chat_rag.py` | **`7 / 7` Passed** | `0.661s` |
| `backend/tests/test_medical_chat_e2e.py` | **`8 / 8` Passed** (`15` scenarios) | `0.655s` |

---

## 5. Remaining Limitations & Live Verification Requirement

- **Live verification still required:** Automated tests mocked `Groq` per Step 8D-1 restrictions; **live Groq behavior with `max_completion_tokens=2048` has not yet been tested** and must be verified on the formerly truncated cases (`LQ07`, `LQ08`, `LQ10`, `LQ13`, `LQ16`, `LQ17`, `LQ18`) when approved.
- **Scope:** Out-of-scope `sources` (`LQ19`) and unsupported parametric answers (`LQ20`) are intentionally left for Step 8D-2 / 8E as instructed.
