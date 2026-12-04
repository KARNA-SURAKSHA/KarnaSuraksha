# KarnaSuraksha RAG — Step 5D: Embedding Generation Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Source Chunks:** `medical_knowledge_base/chunks_v2/chunks.json`  
**Output Directory:** `medical_knowledge_base/embeddings/`

---

## 1. Summary & Inference Configuration

| Parameter | Value |
|---|---|
| Total documents represented | **29 / 29** (`DOC001`–`DOC029`) |
| Total chunks embedded | **1,146 / 1,146** (`0` failed, `0` skipped) |
| Model | `BAAI/bge-small-en-v1.5` (local ONNX: `backend/models/bge-small-en-v1.5/onnx/model.onnx`) |
| Inference runtime | `onnxruntime==1.32.0` (`CPUExecutionProvider`) |
| Tokenizer | `tokenizers==0.23.3` (`tokenizer.json`, `max_length=512`, `truncation=False`) |
| Pooling & Normalization | CLS pooling (`last_hidden_state[:, 0, :]`), **L2 normalized**, `float32` |
| Embedding dimensions | **384** |
| Batch size | **16** (`72` batches) |
| Inference time | **196.01 s** (`~3 min 16 s`) |
| Total script time | **197.65 s** |
| Average time per chunk | **171.04 ms / chunk** |

---

## 2. Output Files

| File | Size | Description |
|---|---|---|
| `medical_knowledge_base/embeddings/embeddings.npy` | `1,719.12 KB` | `float32` matrix of shape `(1146, 384)` |
| `medical_knowledge_base/embeddings/embedding_metadata.json` | `507.61 KB` | Aligned 1,146-record metadata index (`row_index`, `chunk_id`, `document_id`, `document_title`, `source_filename`, `source_category`, `publisher_or_source`, `chunk_index`, `total_chunks`, `page_reference`, `token_count`) |
| `medical_knowledge_base/embeddings/embedding_manifest.json` | `1.12 KB` | Full model, tokenizer, runtime, and validation manifest |

---

## 3. Validation Results

| Check | Result |
|---|---|
| Exact embedding count | **1,146** (matches `chunks_v2/chunks.json`) |
| Matrix shape & dtype | `(1146, 384)`, `float32` |
| Finite check (`np.all(np.isfinite)`) | **Passed** (`0` NaN, `0` Inf) |
| L2 norm range | `1.000000` – `1.000000` |
| Batch vs. single-item parity (row 0) | Max abs diff `0.00e+00` |
| Unique `chunk_id`s | **1,146** |
| Source documents represented | **29 / 29** |
| Truncated chunks | **0** (max token length observed: `380 <= 512`) |
| Metadata row order parity | Exact 1:1 match with `chunks_v2/chunks.json` |

---

## 4. Cosine-Similarity Sanity Check

Computed via dot product on L2-normalized vectors *(note: this is a basic sanity check only and is not by itself a full retrieval benchmark)*:

| Chunk Pair | Relationship | Cosine Similarity |
|---|---|---:|
| `DOC001_CHUNK_0001` vs `DOC001_CHUNK_0002` | Adjacent chunks (Dengue Guidelines) | `0.8342` |
| `DOC003_CHUNK_0001` vs `DOC003_CHUNK_0002` | Adjacent chunks (Chikungunya Guidelines) | `0.8120` |
| `DOC007_CHUNK_0001` vs `DOC011_CHUNK_0001` | Topically related (Typhoid vs Safe Water & Food Hygiene) | `0.6127` |
| `DOC001_CHUNK_0001` vs `DOC027_CHUNK_0001` | Unrelated (Dengue vs Oral Health) | `0.5901` |

---

## 5. Errors & Warnings

- **Errors:** None.
- **Warnings:** None.
- **Untouched Assets:** ChromaDB was not configured, chatbot/FastAPI routes were not modified, and `chunks/`, `chunks_v2/`, `cleaned_text/`, `extracted_text/`, and original PDFs remain untouched.
