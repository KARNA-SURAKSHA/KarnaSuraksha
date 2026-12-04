# KarnaSuraksha RAG — Step 7B: Standalone RAG Retrieval Service Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Scope:** Standalone retrieval service implementation & testing (not yet integrated with chatbot)

---

## 1. Files Created

| File | Purpose |
|---|---|
| `backend/app/services/rag_retrieval_service.py` | Thread-safe singleton `RagRetrievalService` + `retrieve_medical_knowledge()` helper |
| `backend/test_rag_retrieval.py` | Standalone test script for 8 citizen queries, repeatability, and error-handling |
| `medical_knowledge_base/metadata/rag_retrieval_service_report.md` | This implementation & test report |

*(All existing chatbot files, routes, frontend files, ChromaDB data, embeddings, chunks, and source PDFs remain untouched.)*

---

## 2. Model & ChromaDB Initialization Details

- **Singleton Pattern:** Thread-safe lazy initialization (`threading.Lock`) via `get_rag_retrieval_service()` so the ONNX model and ChromaDB `PersistentClient` are loaded once per process (`445.9 ms` cold init).
- **Model & Tokenizer:**
  - `backend/models/bge-small-en-v1.5/tokenizer.json` (`tokenizers.Tokenizer`, `enable_truncation(max_length=512)`)
  - `backend/models/bge-small-en-v1.5/onnx/model.onnx` (`onnxruntime.InferenceSession`, `providers=["CPUExecutionProvider"]`)
  - Official BGE v1.5 query prefix: `"Represent this sentence for searching relevant passages: "`
  - CLS pooling (`last_hidden_state[:, 0, :]`) + L2 normalization (`384`-d `float32`)
- **ChromaDB:**
  - `chromadb.PersistentClient(path=".../medical_knowledge_base/vector_store/chroma_db")`
  - Collection: `karnasuraksha_medical_knowledge` (`embedding_function=None`, `1,146` indexed chunks)

---

## 3. Retrieval Configuration & Result Structure

- **Candidate retrieval (`candidate_k`):** `8`
- **Final selected (`top_k`):** `5`
- **Soft per-document cap (`max_per_doc`):** `3` chunks per `document_id` (preserves original rank order and backfills if needed)
- **Distance threshold:** None enforced (cosine `distance` returned as diagnostic metadata)
- **Returned fields per item:** `chunk_id`, `document_id`, `document_title`, `source_filename`, `category`, `topic`, `page_reference`, `publisher_or_source`, `text`, `distance`

---

## 4. Standalone Test Results (`backend/test_rag_retrieval.py`)

| # | Query | Results | Time (ms) | Top-1 Chunk & Document | Top-1 Dist |
|---|---|---:|---:|---|---:|
| 1 | What are the warning signs of dengue? | 5 | 16.7 | `DOC001_CHUNK_0036` (`DOC001` p.42) | 0.179457 |
| 2 | How can malaria be prevented? | 5 | 11.2 | `DOC002_CHUNK_0156` (`DOC002` p.76) | 0.254160 |
| 3 | What causes typhoid? | 5 | 11.4 | `DOC007_CHUNK_0000` (`DOC007` p.1) | 0.172341 |
| 4 | How can we prevent mosquito breeding? | 5 | 8.9 | `DOC010_CHUNK_0000` (`DOC010` p.1) | 0.196099 |
| 5 | Why is handwashing important? | 5 | ~11 | `DOC012_CHUNK_0000` (`DOC012` p.1) | — |
| 6 | What are the precautions for respiratory infections? | 5 | 11.9 | `DOC014_CHUNK_0000` (`DOC014` p.1) | 0.171440 |
| 7 | What are the basic nutrition recommendations? | 5 | 10.8 | `DOC025_CHUNK_0000` (`DOC025` p.1) | 0.225550 |
| 8 | What should we do during a public-health emergency? | 5 | 14.9 | `DOC019_CHUNK_0000` (`DOC019` p.1) | 0.203493 |

- **Repeatability:** Passed — repeated runs of the same query returned identical `chunk_id`s and cosine distances.
- **Error-handling verified:**
  - Empty (`""`) and whitespace (`"   "`) queries return `[]` immediately.
  - Missing model directory / missing ChromaDB directory / missing collection / query exceptions are logged internally via `logging` without raising uncaught exceptions or returning fabricated text, degrading safely to `[]`.

---

## 5. Issues Encountered

- None. All 8 queries, repeatability checks, and error-handling checks passed cleanly on CPU in `8.9–16.7 ms` per query.
