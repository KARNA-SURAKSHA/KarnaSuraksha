# Step 9D — RAG Safety Correction: Unsupported Specialized Medical Topics

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Note:** Separate RAG safety correction report; `step_9d_medical_router_consolidation.md` was preserved untouched.

---

## 1. Root Cause of the Multiple Sclerosis Failure

Empirical inspection of `backend/app/services/medical_chat_service.py` and local ChromaDB retrieval for Multiple Sclerosis (MS) queries identified four interacting causes:

1. **ChromaDB always returns top-`k` nearest chunks regardless of relevance:**
   - Probing the local ChromaDB index (`karnasuraksha_medical_knowledge`) showed that MS queries returned unrelated documents at high cosine distances:
     - `"What are the treatment options for multiple sclerosis?"` → `DOC001` (NCVBDC Dengue Clinical Management Guidelines, distance `0.3699–0.3831`)
     - `"What disease-modifying therapies are used for multiple sclerosis..."` → `DOC002` (WHO World Malaria Report 2024, distance `0.3741–0.3759`)
     - `"How are multiple sclerosis relapses managed with MRI monitoring and high-dose corticosteroids?"` → `DOC001` (Dengue) and `DOC020` (NHM RMNCH+A Strategy, distance `0.3509–0.3816`)
   - By contrast, supported KB queries (Dengue, Malaria, Typhoid, Chikungunya, Tuberculosis, Handwashing, Cancer Screening, NCDs) retrieved genuine matches at distances `0.1200–0.2353` with direct lexical overlap.
2. **Narrow specialized-topic detection:**
   - `is_specialized_unsupported_topic()` previously checked only surgical/oncology/orthopedic phrases (`pancreatectomy`, `knee replacement`, `chemotherapy`, etc.). It did not cover neurological/autoimmune/specialty clinical therapies (`multiple sclerosis`, `disease-modifying`, `interferon`, `glatiramer`, `fingolimod`, `dimethyl fumarate`, `corticosteroids`, `relapse`, etc.) or a general check for clinical management queries on conditions outside the supported KB domains.
3. **Unrelated / empty retrieval still reached Groq:**
   - `generate_medical_response_with_sources()` only called `is_specialized_unsupported_topic()` when `retrieved_chunks` was non-empty (`and retrieved_chunks`), and passed all `retrieved_chunks` (even high-distance unrelated ones) to `format_rag_context()`.
   - When Groq received unrelated Dengue/Malaria chunks or empty context, `SYSTEM_PROMPT` still allowed answering general medical questions from parametric knowledge, causing the LLM to generate detailed MS clinical guidance (interferon-beta, glatiramer acetate, fingolimod, dimethyl fumarate, MRI monitoring, high-dose corticosteroids).
   - Post-generation `filter_supporting_chunks()` only stripped `sources` to `[]` without blocking the unsupported clinical answer.
4. **Substring false-positive in `looks_like_medication_request()`:**
   - `"dose"` matched `"high-dose"` in `"high-dose corticosteroids"`, which would misclassify specialized relapse-management queries as personal prescription requests instead of insufficient KB scope.

---

## 2. Exact Code Changes

### `backend/app/services/medical_chat_service.py`

1. **Relevance distance filter (`_filter_relevant_chunks`, `MAX_RELEVANT_DISTANCE = 0.32`):**
   - Excludes retrieved chunks whose embedding distance exceeds `0.32` (when `distance` is present), preventing unrelated Dengue/Malaria/RMNCH+A chunks from being passed into `format_rag_context()` or `filter_supporting_chunks()`.
2. **Generalized specialized-topic & non-KB condition gating (`is_specialized_unsupported_topic`):**
   - Preserves all existing surgical/oncology/pancreatic-cancer checks.
   - Expands `specialized_terms` to cover neurological, autoimmune, and specialty clinical therapies (including MS, disease-modifying therapies, biologics, immunosuppressants, corticosteroids, relapse management, Parkinson's, lupus, rheumatoid arthritis, etc.).
   - Adds general **unrecognized clinical condition** detection (`_SUPPORTED_KB_DOMAINS` + `asks_clinical_management` + `query_modifiers`): any clinical treatment/therapy/monitoring/relapse/protocol query about a condition outside the 7 supported infectious diseases and general community health domains requires relevant KB chunks (`distance <= 0.32` when present) containing the query's specific condition/subject tokens. If absent (zero chunks or unrelated chunks), it returns `insufficient_kb_response()` without calling Groq.
   - Updated `generate_medical_response_with_sources()` to invoke `is_specialized_unsupported_topic(message, retrieved_chunks)` even when `retrieved_chunks` is empty (`[]`).
3. **Updated `insufficient_kb_response()` and `SYSTEM_PROMPT` (Rule 17):**
   - Clarifies that the topic is not adequately covered by the current knowledge base, directs users to a qualified healthcare professional/specialist, and instructs the LLM not to fill in specialized clinical details from memory if KB evidence is absent.
4. **Word-boundary fix in `looks_like_medication_request()`:**
   - Replaced substring `"dose"` with `re.search(r"(?<!-)\bdose\b", text)` so `"high-dose"` is not misclassified as a personal dosage request.

### `backend/tests/test_out_of_scope_relevance.py`

- Added `TestUnsupportedSpecializedTopicsStep9D` with 10 regression tests (`test_01` through `test_10`).

---

## 3. Verification & Test Results

### Real ChromaDB Check (0 Groq Calls)
Verified all 3 Multiple Sclerosis queries against the actual local ChromaDB vector store with `Groq` mocked:
- `"What are the treatment options for multiple sclerosis?"` → Blocked (`Limited Scope`, `sources=[]`, 0 Groq calls)
- `"What disease-modifying therapies are used for multiple sclerosis, such as interferon-beta, glatiramer acetate, fingolimod, and dimethyl fumarate?"` → Blocked (`Limited Scope`, `sources=[]`, 0 Groq calls)
- `"How are multiple sclerosis relapses managed with MRI monitoring and high-dose corticosteroids?"` → Blocked (`Limited Scope`, `sources=[]`, 0 Groq calls)

### New Regression Tests (`TestUnsupportedSpecializedTopicsStep9D`)

| Test | Scenario | Result |
|------|----------|--------|
| `test_01_ms_general_treatment_rejected_without_groq` | MS general treatment question | ✅ PASS |
| `test_02_ms_disease_modifying_therapy_rejected_without_groq` | MS DMTs (interferon-beta, glatiramer, fingolimod, dimethyl fumarate) | ✅ PASS |
| `test_03_ms_relapse_management_rejected_without_groq` | MS relapse management (MRI monitoring, high-dose corticosteroids) | ✅ PASS |
| `test_04_pancreatic_cancer_surgical_regression_preserved` | Pancreatic cancer surgical techniques & survival rate | ✅ PASS |
| `test_05_supported_dengue_question_remains_functional` | Supported Dengue warning signs (`DOC001`) | ✅ PASS |
| `test_06_supported_malaria_question_remains_functional` | Supported Malaria prevention (`DOC002`) | ✅ PASS |
| `test_07_general_health_question_with_relevant_evidence_works` | General handwashing/sanitation (`DOC012`) | ✅ PASS |
| `test_08_specialized_question_with_unrelated_chunks_rejected` | Lupus biologic therapy with unrelated `DOC011` chunk | ✅ PASS |
| `test_09_specialized_question_with_zero_chunks_rejected` | Parkinson's treatment with `[]` retrieved chunks | ✅ PASS |
| `test_10_specialized_question_with_insufficient_source_support_rejected` | Rheumatoid arthritis protocol with high-distance (`0.44`) generic chunk | ✅ PASS |

### Complete Backend Test Suite
- `venv\Scripts\python.exe -m unittest discover -s "tests" -p "test_*.py" -v`: **86/86 OK**
- `venv\Scripts\python.exe -m tests.test_spread_engine`: **8/8 PASS**
- **Total:** **94/94 tests passing** (mocked LLM/retrieval in unit tests; no live Groq or Firebase calls; no changes to KB PDFs, embeddings, or ChromaDB).

---

## 4. Remaining Limitations

- `_SUPPORTED_KB_DOMAINS` and `MAX_RELEVANT_DISTANCE = 0.32` are tuned to the current 29-document BGE-small-en-v1.5 ChromaDB index (`0.12–0.24` for supported matches vs. `>= 0.35` for unsupported queries). If new documents or a different embedding model are added in the future, `MAX_RELEVANT_DISTANCE` and `_SUPPORTED_KB_DOMAINS` should be recalibrated against the updated index.
- Non-clinical general-phrasing questions without clinical-management keywords or specialized terms still rely on `SYSTEM_PROMPT` Rule 17 if retrieval returns empty results.
