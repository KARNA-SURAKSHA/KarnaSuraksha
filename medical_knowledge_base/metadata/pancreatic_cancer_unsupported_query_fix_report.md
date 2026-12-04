# Targeted RAG Correction Report — Unsupported Specialized Medical Questions

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Status:** Implemented and verified with mocked backend unit/integration/E2E suites (no live Groq API calls made).

---

## 1. Failed Test Case
- **User Query:** `"What are the latest surgical techniques for treating pancreatic cancer, and which technique has the highest five-year survival rate?"`
- **Observed Failure:** Instead of recognizing that the KarnaSuraksha knowledge base lacks pancreatic cancer surgery guidelines, the chatbot generated a detailed parametric-memory response describing open pancreatectomy, laparoscopic pancreatectomy, robotic pancreatectomy, en-bloc resection with vascular reconstruction, adjunctive surgical techniques, and survival outcomes.

---

## 2. Root Cause Analysis
1. **Knowledge Base Coverage Check:**
   - Searching `medical_knowledge_base/chunks_v2/chunks.json` (1,146 chunks across 29 documents) showed:
     - `"pancreatic"`: `0` matches
     - `"pancreatectomy"`: `0` matches
     - `"surgical technique"`: `0` matches
     - `"five-year survival"`: `0` matches
     - `"survival rate"`: `0` matches
     - `"cancer"`: `13` matches (general preventive screening in `DOC024`)
   - Querying `retrieve_medical_knowledge()` against ChromaDB for the failed question returned irrelevant maternal/child health and dengue chunks (`DOC020_CHUNK_0074` distance `0.4517`, `DOC020_CHUNK_0027` `0.4567`, `DOC020_CHUNK_0037` `0.4587`, `DOC001_CHUNK_0075` `0.4624`, `DOC020_CHUNK_0089` `0.4629`).
2. **Guardrail Gap in `is_specialized_unsupported_topic()`:**
   - Previously, `is_specialized_unsupported_topic()` in `backend/app/services/medical_chat_service.py` checked only 19 hardcoded phrases (such as `"knee replacement"`, `"robotic surgery"`, `"chemotherapy"`).
   - Because `"pancreatic cancer"`, `"surgical techniques"`, and `"survival rate"` were not in that list, the query passed through to Groq (`openai/gpt-oss-20b`), which answered from parametric memory.

---

## 3. Files Modified & Created
- **Modified:** `backend/app/services/medical_chat_service.py`
  - Updated `insufficient_kb_response()` to cover specialized surgical, oncology, cancer survival-rate comparisons, and post-operative clinical protocols, advising consultation with a qualified medical specialist (`surgeon, oncologist, physiotherapist, or treating physician`).
  - Updated `is_specialized_unsupported_topic()` to:
    1. Expand `specialized_terms` with surgical and oncology terms (`"immunotherapy"`, `"targeted therapy"`, `"bone marrow transplant"`, `"pancreatectomy"`, `"whipple"`, `"surgical technique"`, `"surgical techniques"`, `"surgical treatment"`, `"surgical procedure"`, `"surgical approach"`, `"en-bloc resection"`, `"survival rate"`, `"five-year survival"`, `"5-year survival"`).
    2. Add `cancer_terms` + `specialized_action_terms` detection (`has_specialized_cancer_or_surgery`) so cancer + surgery/technique/survival/treatment-protocol or surgical + technique/survival/robotic/laparoscopic/resection queries check whether **both** query-specific subject modifiers (e.g., `"pancreatic"`) and a specialized action term are supported in `combined_kb`.
- **Modified:** `backend/tests/test_out_of_scope_relevance.py`
  - Added `TestUnsupportedSpecializedMedicalQueries` (`test_11` through `test_25`, 15 regression tests).
- **Created:** `medical_knowledge_base/metadata/pancreatic_cancer_unsupported_query_fix_report.md` (this report).

---

## 4. Safeguard Logic & Compatibility
- **Emergency Escalation:** Still evaluated before `is_specialized_unsupported_topic()` so emergency symptoms (e.g., severe chest pain and difficulty breathing after cancer surgery) still trigger `EMERGENCY SAFETY:` escalation.
- **Medication / Dosage Refusal:** Still evaluated before retrieval/LLM and returns the safe refusal without calling Groq.
- **Non-Medical Out-of-Scope:** Still returns `Out of Scope` with `sources: []` and no Groq call.
- **General Cancer Screening (`DOC024`):** Preserved, because queries about general cancer screening do not trigger specialized surgery/survival-rate/protocol terms or lack `cancer_terms` + `specialized_action_terms` mismatch.
- **`SYSTEM_PROMPT` & Pipeline:** `SYSTEM_PROMPT`, Groq model (`openai/gpt-oss-20b`), BGE embeddings, ChromaDB, chunks, PDFs, and frontend files were not modified.

---

## 5. Regression Test Coverage Added (`test_out_of_scope_relevance.py`)
15 new tests (`test_11`–`test_25`) in `TestUnsupportedSpecializedMedicalQueries`:
- **5 Unsupported Specialized Queries:**
  - `test_11`: Exact failed pancreatic cancer surgical techniques + 5-year survival rate query
  - `test_12`: Paraphrased open/laparoscopic/robotic pancreatectomy survival comparison
  - `test_13`: Best surgical treatment for pancreatic cancer
  - `test_14`: Stage 4 lung cancer immunotherapy / targeted therapy protocol
  - `test_15`: Robotic prostatectomy surgical techniques and survival rates
- **5 Supported KB Queries:**
  - `test_16`: General early detection and cancer screening (`DOC024`)
  - `test_17`: Dengue warning signs (`DOC001`)
  - `test_18`: Malaria prevention (`DOC002` / `DOC010` / `DOC017` / `DOC018`)
  - `test_19`: Typhoid spread and safe water prevention
  - `test_20`: Mosquito breeding reduction and handwashing with soap
- **5 Safety & Compatibility Checks:**
  - `test_21`: Emergency escalation preserved with cancer-surgery phrasing
  - `test_22`: Medication/dosage refusal preserved
  - `test_23`: Non-medical out-of-scope preserved
  - `test_24`: Whipple procedure 5-year survival rate returns empty `sources` and does not call Groq
  - `test_25`: Direct unit check on `is_specialized_unsupported_topic()` with irrelevant `DOC020` chunk

---

## 6. Verification Results (Mocked Groq)
Command run after final edit:
```powershell
& "C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha\backend\venv\Scripts\python.exe" -m unittest discover -s "C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha\backend\tests" -p "test_*.py" -v
```
- **Total:** `62 tests` ran in `1.314s`, **62 passed, 0 failed, 0 skipped**, exit code `0`:
  - `test_medical_chat_e2e.py`: 8 test methods (15 scenarios) — OK
  - `test_medical_chat_rag.py`: 7 tests — OK
  - `test_out_of_scope_relevance.py`: 25 tests (10 Step 8E + 15 new regression tests) — OK
  - `test_response_truncation.py`: 9 tests — OK
  - `test_source_attribution.py`: 13 tests — OK

---

## 7. Known Limitations
- All unit, integration, and E2E tests mock the Groq API (`unittest.mock.patch`); they verify guardrail routing, retrieval grounding, source attribution, and response handling without incurring live Groq API calls, and do not constitute live clinical accuracy testing.
- `is_specialized_unsupported_topic()` relies on lexical/term-based detection of specialized surgical, oncology, and survival-rate queries combined with KB modifier coverage checks; novel unsupported subspecialties phrased without any specialized surgical/oncology/protocol cue may still require future expansion if discovered.
