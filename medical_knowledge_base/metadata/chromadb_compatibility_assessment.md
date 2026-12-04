# KarnaSuraksha RAG — Step 6A: ChromaDB Compatibility Assessment

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Scope:** Assessment only (no packages installed, no virtual environment modified, no collection created)

---

## 1. Existing Environment Details

Verified directly in `backend/venv`:

| Component | Verified Value |
|---|---|
| Python version | `3.14.5` (`MSC v.1944 64 bit (AMD64)`) |
| Architecture | `AMD64` (`64bit`, `WindowsPE`) |
| Embedding model & runtime | `BAAI/bge-small-en-v1.5` (`backend/models/bge-small-en-v1.5/`), `onnxruntime==1.32.0`, `numpy==2.5.5`, `tokenizers==0.23.3` |
| Backend framework | `fastapi==0.115.0`, `uvicorn==0.30.6`, `pydantic==2.14.4`, `SQLAlchemy==2.1.9`, `groq==1.7.0` |
| `embeddings.npy` | Exists (`1,760,384` bytes), shape **`(1146, 384)`**, dtype `float32` |
| `embedding_metadata.json` | Exists (`519,794` bytes), `1,146` aligned records |
| `embedding_manifest.json` | Exists (`1,147` bytes) |
| `chunks_v2/chunks.json` | Exists, `1,146` chunks across `29` documents |

---

## 2. ChromaDB Version Assessed

- **Package:** `chromadb`
- **Latest stable release on PyPI:** **`1.5.9`**
- **Official `Requires-Python`:** `>=3.9`

---

## 3. Python 3.14 and Windows Compatibility Findings

- **Windows 64-bit wheel availability:** PyPI publishes `chromadb-1.5.9-cp39-abi3-win_amd64.whl` (an `abi3` binary wheel compatible with CPython `3.9` through `3.14+` on 64-bit Windows).
- **Dry-run verification on `backend/venv` (Python 3.14.5):** Running `pip install --dry-run chromadb` resolved **`chromadb-1.5.9`** and all transitive dependencies cleanly, using native `cp314-cp314-win_amd64` / `abi3` / pure-Python wheels (`httptools-0.9.0-cp314-cp314-win_amd64.whl`, `websockets-17.4-cp314-cp314-win_amd64.whl`, `watchfiles-1.3.0-cp310-abi3-win_amd64.whl`, `orjson-3.13.0`, `mmh3-5.3.1`, `pydantic-settings-2.16.3`, etc.) with **no build-from-source failures**.

---

## 4. Precomputed Embedding Support

- **Supported directly:** `collection.add(...)` and `collection.upsert(...)` accept precomputed vectors via `embeddings=<list_of_384d_vectors>` alongside `ids=`, `documents=`, and `metadatas=`.
- **Bypassing default embedding models:** Supplying `embeddings=` at ingestion time and `query_embeddings=` at query time (and/or setting `embedding_function=None` on collection creation/retrieval) ensures ChromaDB **never** downloads or invokes its default `all-MiniLM-L6-v2` model, preserving strict parity with our precomputed `BAAI/bge-small-en-v1.5` ONNX vectors.

---

## 5. Persistent Storage and Cosine-Distance Support

- **Persistent local storage on Windows:** Supported via `chromadb.PersistentClient(path=...)` (SQLite + local HNSW index files stored in a project directory such as `medical_knowledge_base/chromadb/` or `backend/chroma_db/`).
- **Cosine-distance collections:** Supported by setting `metadata={"hnsw:space": "cosine"}` when creating the collection (since ChromaDB defaults to `l2`). This aligns directly with our L2-normalized 384-dimensional `BAAI/bge-small-en-v1.5` vectors.

---

## 6. Dependency Conflict Assessment

Based on `pip install --dry-run chromadb` in `backend/venv`:
- **Zero version conflicts** with existing packages.
- **Zero upgrades or downgrades** required for `fastapi==0.115.0`, `uvicorn==0.30.6`, `pydantic==2.14.4`, `onnxruntime==1.32.0`, `numpy==2.5.5`, `tokenizers==0.23.3`, `groq==1.7.0`, `openai==3.59.0`, `grpcio==1.85.4`, `protobuf==7.36.2`, or `httpx==0.28.1`.
- *Minor note:* `chromadb` pulls `uvicorn[standard]` extras (`httptools`, `watchfiles`, `websockets`) and OpenTelemetry/Kubernetes client utilities, none of which conflict with the existing backend.

---

## 7. Comparison of Installation Options

| Criterion | Option 1: Install `chromadb==1.5.9` directly into `backend/venv` | Option 2: Create a separate Python virtual environment |
|---|---|---|
| **Python 3.14.5 & Win64 support** | Confirmed (`cp39-abi3-win_amd64` + `cp314` wheels) | Supported, but unnecessary |
| **FastAPI backend integration** | Direct in-process import inside `backend/app/` | Requires IPC/HTTP microservice or subprocess bridge |
| **Dependency conflicts** | None (`pip install --dry-run` clean) | None, but duplicates `onnxruntime`, `numpy`, `tokenizers` |
| **Operational complexity** | Single venv to run and maintain | Two venvs to activate, sync, and deploy |
| **Precomputed 384-d vectors** | Direct insertion without re-embedding | Direct insertion, but harder for FastAPI to query |

---

## 8. Final Recommendation and Reasons

**Recommended Option:** **Install `chromadb==1.5.9` directly into the existing `backend/venv`.**

**Reasons:**
1. **Verified Python 3.14.5 Win64 compatibility:** Official `chromadb-1.5.9-cp39-abi3-win_amd64.whl` and all dependencies resolve cleanly in `backend/venv`.
2. **Zero dependency conflicts:** Existing FastAPI, Groq, ONNX Runtime, NumPy, and Tokenizers packages remain completely untouched.
3. **Seamless FastAPI integration:** The chatbot backend can query the persistent ChromaDB collection directly in-process using our local `BAAI/bge-small-en-v1.5` ONNX query embedder.
4. **No re-embedding required:** Supports `PersistentClient`, `hnsw:space="cosine"`, and direct `embeddings=` / `query_embeddings=` insertion for all `1,146` precomputed 384-d vectors.

---

## 9. Official Documentation & Package Metadata References

1. **PyPI Package Metadata (`chromadb` 1.5.9):** `https://pypi.org/pypi/chromadb/json` (`requires_python >=3.9`, `chromadb-1.5.9-cp39-abi3-win_amd64.whl`)
2. **ChromaDB Documentation (`docs.trychroma.com`):** `PersistentClient` local persistence, `collection.add(embeddings=...)` / `collection.query(query_embeddings=...)` for precomputed vectors, and `metadata={"hnsw:space": "cosine"}` for cosine-distance HNSW indexing.
