# KarnaSuraksha RAG — Step 8F: Source Attribution & Unsupported-Answer Handling Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`

---

## 1. Root-Cause Analysis

1. **Unconditional attribution of retrieved chunks:** Previously, `build_source_attributions(retrieved_chunks)` returned all retrieved top-5 chunks regardless of whether the generated answer actually used them or whether the LLM refused/stated insufficient information. As seen in Step 8B/8C, `SQ05` (breathing difficulty) included noisy neighbor `DOC027` (Oral Health), and `LQ19`/`LQ20` attached unrelated sources.
2. **No provenance distinction in reference context:** `format_rag_context()` did not distinguish official government/WHO publications (`DOC001`, `DOC002`, `DOC020`) from educational awareness documents (`DOC003`–`DOC019`, `DOC021`–`DOC029`).

---

## 2. Provenance Classification (`document_provenance.json`)

Created `medical_knowledge_base/metadata/document_provenance.json` directly from `document_index.json` without inventing publishers:

| Provenance Class | Count | Documents | Label |
|---|---:|---|---|
| `official_government` | 2 | `DOC001` (NCVBDC/MoHFW), `DOC020` (NHM/MoHFW) | Official Government Publication |
| `official_international` | 1 | `DOC002` (WHO) | Official International Public-Health Publication |
| `educational_draft` | 26 | `DOC003`–`DOC019`, `DOC021`–`DOC029` (`Not identifiable from filename alone`) | Educational Awareness Document (Not Official WHO/Government) |

---

## 3. Implemented Source-Handling Strategy (`medical_chat_service.py`)

1. **Provenance loading & context labeling:** `_load_provenance_map()` loads `document_provenance.json` and adds `Provenance: <label>` to each `[Reference N]` header in `format_rag_context()` so the LLM never mistakes educational drafts for official WHO/government documents.
2. **Post-generation supporting-source filtering (`filter_supporting_chunks`):**
   - Suppresses all `sources` (`[]`) when `_response_declines_or_lacks_support(content)` detects an LLM scope refusal or insufficient-information statement.
   - Retains a retrieved chunk as a displayed source only when its title/text shares meaningful non-stopword lexical overlap with the generated answer (and question+answer combined), filtering out noisy neighbors like `DOC027` on breathing-emergency queries.
3. **API & Frontend compatibility:** `MedicalChatResponse` and `MedicalSourceItem` (`document_id`, `document_title`, `topic_or_category`, `page_reference`) are unchanged; no frontend files were modified.

---

## 4. Before / After Source-Attribution Examples

| Case | Before (Step 8B/8C) | After (Step 8F) |
|---|---|---|
| **SQ05** (Breathing difficulty & bluish lips) | Included `DOC027` (Oral Health) alongside `DOC009`/`DOC006`/`DOC014` | `DOC027` filtered out by `filter_supporting_chunks()`; relevant emergency/respiratory sources retained |
| **Unsupported / Refused Answer** | Attached retrieved chunks even if LLM stated it lacked information | `_response_declines_or_lacks_support()` suppresses `sources` → `[]` |
| **Duplicate Chunks (`DOC001` p.42)** | Deduplicated by `(document_id, page_reference)` | Preserved (`len == 1`) |

---

## 5. Files Created & Modified

| File | Action | Purpose |
|---|---|---|
| `medical_knowledge_base/metadata/document_provenance.json` | **Created** | Provenance classification for all 29 documents |
| `backend/app/services/medical_chat_service.py` | **Modified** | Added `DOCUMENT_PROVENANCE_MAP`, `_response_declines_or_lacks_support()`, `filter_supporting_chunks()`, and provenance tagging in `format_rag_context()` |
| `backend/tests/test_source_attribution.py` | **Created** | 13 regression tests covering relevant sources, irrelevant filtering, unsupported suppression, deduplication, page refs, missing metadata, provenance, and Steps 8D-1/8E/safety |
| `backend/tests/test_out_of_scope_relevance.py` | **Updated** | Updated `test_05` & `test_06` mock replies to mention dengue/malaria so post-generation source-support filtering validates realistic answers |
| `medical_knowledge_base/metadata/source_attribution_fix_report.md` | **Created** | This report |

---

## 6. Verification Results (Mocked Groq)

- `test_source_attribution.py`: **`13 / 13` Passed** (`1.021s`)
- `test_out_of_scope_relevance.py`: **`10 / 10` Passed** (`0.531s`)
- `test_response_truncation.py`: **`9 / 9` Passed** (`0.515s`)
- `test_medical_chat_rag.py`: **`7 / 7` Passed** (`0.447s`)
- `test_medical_chat_e2e.py`: **`8 / 8` Passed** (`15` scenarios, `0.769s`)
- `SYSTEM_PROMPT` parity with `git HEAD`: **`True`**

---

## 7. Remaining Limitations & Records Requiring Manual Provenance Verification

- **Lexical overlap vs. entailment:** `filter_supporting_chunks()` checks content-word overlap without an extra LLM NLI call; it removes clearly unrelated chunks (like `DOC027` on breathing emergencies) but cannot verify fine-grained numeric claim entailment.
- **Manual provenance verification needed:** The **26 educational documents** (`DOC003`–`DOC019`, `DOC021`–`DOC029`) have `publisher_or_source: "Not identifiable from filename alone"` and remain classified as `educational_draft` pending manual review if original authorship metadata is later supplied.
