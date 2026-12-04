# KarnaSuraksha RAG — Step 5C: Embedding Environment Setup & Model Test Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Approved Model:** `BAAI/bge-small-en-v1.5`  
**Approved Chunk Source:** `medical_knowledge_base/chunks_v2/chunks.json` (`1,146` chunks)

---

## 1. Python & Package Versions (`backend/venv`)

- **Python:** `3.14.5` (`MSC v.1944 64 bit (AMD64)`, Windows `AMD64` / `64bit`)
- **System Python:** Untouched.
- **Existing Chatbot & Backend Dependencies Preserved:** `fastapi==0.115.0`, `uvicorn==0.30.6`, `groq==1.7.0`, `openai==3.59.0`, `SQLAlchemy==2.1.9`, `pydantic==2.14.4`, `firebase_admin==7.8.0`, `tiktoken==0.14.0`.

**Installed / Used Embedding Inference Packages (`backend/venv` only):**

| Package | Version | Role |
|---|---|---|
| `onnxruntime` | `1.32.0` (`cp314-cp314-win_amd64`) | Local CPU ONNX inference (`CPUExecutionProvider`) |
| `numpy` | `2.5.5` (`cp314-cp314-win_amd64`) | Tensor I/O, CLS pooling, L2 normalization |
| `tokenizers` | `0.23.3` (`cp310-abi3-win_amd64`) | Official `BAAI/bge-small-en-v1.5` WordPiece tokenization (`max_length=512`) |
| `huggingface-hub` | `2.4.0` | One-time model download |
| `flatbuffers` | `25.12.19` | `onnxruntime` runtime dependency |

---

## 2. Selected Inference Library & Justification

**Selected Stack:** `onnxruntime` + `tokenizers` + `numpy` (using official `onnx/model.onnx` from `BAAI/bge-small-en-v1.5`).

**Comparison via `pip install --dry-run` in `backend/venv`:**
- `sentence-transformers==6.3.0` would have installed **21 packages** including `torch==2.15.0`, `transformers==5.24.1`, `scipy==1.18.1`, `scikit-learn==1.9.1`, `sympy==1.14.0`, `networkx==3.7`, `rich==15.0.0`, and `typer==0.29.2`.
- `onnxruntime==1.32.0` + `numpy==2.5.5` required only **3 packages** (`onnxruntime`, `numpy`, `flatbuffers`), all with native `cp314-win_amd64` wheels, fast CPU inference (`~112–150 ms` per ~350-token chunk on Xeon E5-2609 v4), and fast offline startup (`332.2 ms`).

---

## 3. Model Location & Offline Verification

**Local Directory:** `backend/models/bge-small-en-v1.5/`

| File | Size |
|---|---|
| `onnx/model.onnx` | `126.93 MB` |
| `tokenizer.json` | `0.68 MB` |
| `vocab.txt` | `0.22 MB` |
| `config.json`, `tokenizer_config.json`, `special_tokens_map.json`, `1_Pooling/config.json` | `< 0.01 MB` each |

- **Pooling Configuration (`1_Pooling/config.json`):** `word_embedding_dimension: 384`, `pooling_mode_cls_token: true` (`last_hidden_state[:, 0, :]`).
- **Offline Loading Result:** Loaded from local files only (no network access in sandbox) in **`332.2 ms`** using `CPUExecutionProvider`.
- **Embedding Dimension:** **`384`** (`float32`).
- **Normalization Test:** Raw CLS vector L2 norms (`~9.12–9.18`) normalized cleanly to **`1.000000`** with `np.all(np.isfinite(...)) == True`.

---

## 4. Five-Sample CPU Inference Test (`chunks_v2/chunks.json`)

Tested 5 representative chunks from 5 distinct `source_category` groups (results were **not** saved to the knowledge base):

| Chunk ID | Category | BGE Tokens (incl. `[CLS]`/`[SEP]`) | Dim | Finite | Norm (Before → After) | Truncated | Inference Time |
|---|---|---:|---:|---|---|---|---:|
| `DOC001_CHUNK_0000` | Infectious Diseases | 366 | 384 | `True` | `9.1363 → 1.000000` | `False` | 138.2 ms |
| `DOC008_CHUNK_0000` | Symptoms and Warning Signs | 377 | 384 | `True` | `9.1777 → 1.000000` | `False` | 149.9 ms |
| `DOC010_CHUNK_0000` | Prevention and Precautions | 371 | 384 | `True` | `9.1153 → 1.000000` | `False` | 137.6 ms |
| `DOC015_CHUNK_0000` | Community Health Awareness | 346 | 384 | `True` | `9.1466 → 1.000000` | `False` | 128.7 ms |
| `DOC020_CHUNK_0000` | General Health Guidance | 288 | 384 | `True` | `9.1753 → 1.000000` | `False` | 112.5 ms |

---

## 5. Compatibility & Status

- **Compatibility Problems:** None. Native `cp314-win_amd64` wheels installed cleanly in `backend/venv` without disturbing FastAPI, Groq, or chatbot dependencies.
- **All Restrictions Respected:** Full 1,146-chunk embedding generation was **not** run; ChromaDB was **not** configured; `chunks_v2/`, cleaned/extracted texts, PDFs, prior reports, and backend application routes/services were **not** modified.
