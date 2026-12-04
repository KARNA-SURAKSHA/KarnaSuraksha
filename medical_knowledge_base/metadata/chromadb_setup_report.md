# KarnaSuraksha RAG — Step 6B: ChromaDB Setup & Vector Store Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Persistent DB Path:** `medical_knowledge_base/vector_store/chroma_db/`

---

## 1. Environment & Installed Versions (`backend/venv`)

- **Python:** `3.14.5` (Windows 64-bit `AMD64`)
- **ChromaDB:** `1.5.9` (`chromadb-1.5.9-cp39-abi3-win_amd64.whl`)
- **Verified Co-Existing Packages (unchanged):**
  - `fastapi==0.115.0`
  - `groq==1.7.0`
  - `onnxruntime==1.32.0`
  - `numpy==2.5.5`
  - `tokenizers==0.23.3`

---

## 2. Database & Collection Configuration

| Setting | Value |
|---|---|
| Client | `chromadb.PersistentClient(path=".../medical_knowledge_base/vector_store/chroma_db")` |
| Collection Name | `karnasuraksha_medical_knowledge` |
| Distance Metric | `cosine` (`metadata={"hnsw:space": "cosine"}`) |
| Embedding Function | `None` (precomputed 384-d `BAAI/bge-small-en-v1.5` vectors only) |
| Embedding Dimension | `384` (`float32`, L2-normalized) |
| Inserted Records | **1,146 / 1,146** (inserted in `2.72 s` across 6 batches of 200) |
| Represented Documents | **29 / 29** (`DOC001`–`DOC029`) |
| Database Size on Disk | **`21.51 MB`** (`22,550,536` bytes) |

### Stored Metadata Fields (All ChromaDB Scalar Types)
- `chunk_id` (`str`)
- `document_id` (`str`)
- `document_title` (`str`)
- `source_filename` (`str`)
- `source_category` (`str`)
- `publisher_or_source` (`str`)
- `chunk_index` (`int`)
- `total_chunks` (`int`)
- `page_reference` (`int`)
- `token_count` (`int`)

---

## 3. Persistence & Parity Validation (After Client Close & Reopen)

| Check | Result |
|---|---|
| Collection exists after reopen | **Passed** (`karnasuraksha_medical_knowledge`) |
| Collection count | **1,146** |
| Unique `chunk_id`s | **1,146** (`0` duplicates) |
| Source documents represented | **29 / 29** |
| Stored embedding dimension | **384** |
| Cosine-distance configuration active | **Passed** (`{'hnsw:space': 'cosine'}`) |
| Document text & metadata parity | **Passed** (exact match against `chunks_v2/chunks.json` & `embedding_metadata.json`) |
| Precomputed vector query without embedding function | **Passed** (returned IDs, distances, documents, metadatas) |

---

## 4. Retrieval Smoke Test (Functionality Check Only)

Executed 3 precomputed-vector queries (`n_results=3`, `embedding_function=None`):

1. **Query `DOC001_CHUNK_0005` (Dengue clinical management):**
   - `#1` `DOC001_CHUNK_0005` (`dist=-0.000000`, `DOC001` p.18)
   - `#2` `DOC001_CHUNK_0003` (`dist=0.090672`, `DOC001` p.18)
   - `#3` `DOC001_CHUNK_0002` (`dist=0.139954`, `DOC001` p.18)
2. **Query `DOC007_CHUNK_0001` (Typhoid symptoms & prevention):**
   - `#1` `DOC007_CHUNK_0001` (`dist=-0.000000`, `DOC007` p.2)
   - `#2` `DOC009_CHUNK_0001` (`dist=0.139629`, `DOC009` p.2)
   - `#3` `DOC007_CHUNK_0000` (`dist=0.141069`, `DOC007` p.1)
3. **Query `DOC022_CHUNK_0001` (Maternal & child health):**
   - `#1` `DOC022_CHUNK_0001` (`dist=0.000000`, `DOC022` p.2)
   - `#2` `DOC022_CHUNK_0002` (`dist=0.147611`, `DOC022` p.3)
   - `#3` `DOC022_CHUNK_0004` (`dist=0.178295`, `DOC022` p.5)

*(Note: Smoke test verifies query mechanics only and is not a full end-to-end retrieval-quality evaluation.)*

---

## 5. Warnings & Limitations

- **None** for installation, insertion, or persistence.
- **Query-time note:** Future live queries must be embedded with the exact same local `BAAI/bge-small-en-v1.5` ONNX model (`L2`-normalized) and passed via `query_embeddings=` (with `embedding_function=None`).
- **Untouched assets:** Original PDFs, `extracted_text/`, `cleaned_text/`, `chunks/`, `chunks_v2/`, `embeddings/`, and all backend/frontend application files were not modified.
