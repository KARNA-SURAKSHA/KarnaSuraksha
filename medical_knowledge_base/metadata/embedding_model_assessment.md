# KarnaSuraksha RAG — Step 5A: Embedding Model Assessment

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Knowledge Base:** `medical_knowledge_base/`  
**Scope:** Assessment only (no models downloaded, no packages installed, no embeddings generated)

---

## 1. Existing Environment and Dependency Findings

### Backend & Chatbot Architecture
- **Python Environment:** `backend/venv` runs **Python 3.14.5** (matching system Python 3.14.5).
- **Web Framework:** `fastapi==0.115.0`, `uvicorn==0.30.6`, `pydantic==2.14.4` (`requirements.txt` + `backend/venv`).
- **Existing Chatbot Route:** `backend/app/routers/medical_chat.py` exposes synchronous `POST /medical-chat` (`def medical_chat(...)`), combining SQLite home-relief context (`build_chat_home_relief_context`) with `generate_medical_response(...)`.
- **LLM Provider:** `backend/app/services/medical_chat_service.py` uses `groq==1.7.0` with `GROQ_MODEL` defaulting to `openai/gpt-oss-20b`. Groq provides chat completions only and does **not** provide an embedding endpoint for this model.
- **Installed Relevant Packages in `backend/venv`:** `tiktoken==0.14.0`, `groq==1.7.0`, `openai==3.59.0`, `requests==2.34.2`, `httpx==0.28.1`.
- **Missing ML/Vector Packages (not yet installed):** `sentence-transformers`, `torch`, `transformers`, `chromadb`, `numpy`, `fastembed` / `onnxruntime`.
- **Python 3.14 Compatibility Note:** Because `backend/venv` is on Python 3.14.5, package wheel availability (especially `torch`, `sentence-transformers`, `onnxruntime`, and `chromadb`) must be verified during Step 5B/6 installation.

### Knowledge Base & Chunking Findings
- **Chunk Files Verified:** `medical_knowledge_base/chunks/chunks.json` (`2,512.0 KB`) and `chunks.jsonl` (`2,457.0 KB`).
- **Report Verified:** `medical_knowledge_base/metadata/chunking_report.json`.
- **Corpus Size:** **29** medical documents (`DOC001`–`DOC029`), **629** chunks total.
- **Token Distribution (`cl100k_base`):** min `183`, average `677.0`, max `1,421` (`DOC002_CHUNK_0113` intact table; 628 of 629 chunks are `183`–`825` tokens).

---

## 2. Comparison of Candidate Embedding Models

| Model | Dimensions | Max Sequence Length | Approx. Size on Disk | Parameters | Retrieval Quality (Medical / Public Health English) | CPU Inference Speed | Integration & Offline Support |
|---|---:|---:|---:|---:|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | 384 | **256 tokens** | ~90 MB | 22.7M | Good for short sentences, weaker on long ~677-token medical passages due to 256-token truncation | Very fast | Excellent (`sentence-transformers`, ChromaDB default) |
| **`BAAI/bge-small-en-v1.5`** *(Recommended)* | **384** | **512 tokens** | **~133 MB** | **33.4M** | **Strong** — substantially higher MTEB retrieval accuracy than MiniLM-L6-v2; handles clinical & public-health terminology well | **Fast** (~20–60 ms/query on CPU) | Excellent (`sentence-transformers`, `fastembed`, ChromaDB) |
| `BAAI/bge-base-en-v1.5` | 768 | 512 tokens | ~438 MB | 109M | Slightly higher (~1–2% over `bge-small-en-v1.5`), best among these 3 on nuanced queries | Moderate (~2.5–3× slower than `bge-small` on CPU) | Excellent (`sentence-transformers`, ChromaDB) |
| `intfloat/e5-small-v2` | 384 | 512 tokens | ~133 MB | 33.4M | Strong (comparable to `bge-small-en-v1.5`), but requires strict `"passage: "` / `"query: "` prefixes | Fast | Good (`sentence-transformers`, ChromaDB) |

### Key Technical Trade-off: Sequence Length vs. Chunk Size
Our chunks average **677 `cl100k_base` tokens**:
- `all-MiniLM-L6-v2` has a **256-token** limit, which would truncate well over half of a typical ~677-token chunk, losing symptoms, warning signs, or prevention steps located later in the chunk.
- `BAAI/bge-small-en-v1.5` and `BAAI/bge-base-en-v1.5` support **512 WordPiece tokens**, capturing roughly twice as much of each chunk (including headings, lead paragraphs, and primary lists) while remaining lightweight.

---

## 3. Recommended Embedding Model & Justification

**Recommended Model:** **`BAAI/bge-small-en-v1.5`**

### Why `BAAI/bge-small-en-v1.5` is the best fit for KarnaSuraksha:
1. **512-token window vs. 256-token truncation:** Avoids the severe truncation penalty of `all-MiniLM-L6-v2` on ~677-token medical chunks.
2. **Strong English medical/public-health retrieval:** Outperforms `all-MiniLM-L6-v2` on dense passage retrieval and semantic matching of symptoms, diseases, prevention guidelines, and warning signs.
3. **Lightweight 384-dimensional vectors:** Produces compact vectors (half the memory and ChromaDB index footprint of 768-dim `bge-base-en-v1.5`) while retaining nearly all of `bge-base`'s retrieval quality for a 629-chunk corpus.
4. **Fast CPU performance:** Ideal for the target 1.70 GHz Xeon CPU both during batch indexing and live chatbot query embedding.
5. **100% local & offline-capable:** Once downloaded and cached locally, it requires zero external API calls, zero API keys, and zero per-token costs.
6. **Clean ChromaDB compatibility:** Works natively via `sentence-transformers` or ChromaDB's embedding functions with cosine distance.

*(Note: `BAAI/bge-base-en-v1.5` is a straightforward future upgrade option if higher retrieval precision is needed later and ~2.5–3× slower CPU query latency is acceptable.)*

---

## 4. Embedding Dimensions

- **Vector dimension:** **`384`** (`float32` per coordinate → `1,536` bytes per vector raw).
- **Total raw vector footprint for 629 chunks:** `629 × 384 × 4 bytes ≈ 0.96 MB` (under 1 MB before ChromaDB HNSW index overhead, which will still be only a few megabytes total).

---

## 5. Estimated Model Storage Requirements

| Component | Estimated Disk Space |
|---|---|
| `BAAI/bge-small-en-v1.5` weights + tokenizer | ~133 MB |
| Python ML runtime (`torch` CPU-only + `transformers` + `sentence-transformers`) | ~600 MB – 1.2 GB *(or ~150–250 MB if using ONNX/FastEmbed)* |
| Saved chunk embeddings (`.npy` / `.json` + metadata) for 629 chunks | ~2–5 MB |

---

## 6. CPU and RAM Considerations (Intel Xeon E5-2609 v4 @ 1.70 GHz, 32 GB RAM)

- **RAM (32 GB):** More than sufficient. Loading `BAAI/bge-small-en-v1.5` in memory takes **~300–500 MB RAM** (including PyTorch runtime). Even alongside FastAPI, SQLite, and ChromaDB, total backend memory usage remains comfortably under ~1.5 GB.
- **CPU (Intel Xeon E5-2609 v4 @ 1.70 GHz, 8 cores / 8 threads, AVX2):**
  - **Batch embedding (629 chunks):** Practical and fast on CPU. With `batch_size=16` or `32` using all CPU cores, embedding all 629 chunks will take roughly **30 seconds to 2 minutes** (one-time offline step).
  - **Live query embedding (1 user question):** Expected latency is **~25–80 ms** per query on CPU once the model is loaded as a singleton at FastAPI startup, which is negligible compared to the Groq LLM completion call.
  - **Important startup note:** Load the embedding model **once** at FastAPI startup (singleton/lifespan cache), never per HTTP request.

---

## 7. Required Python Packages

For standard `sentence-transformers` local inference (CPU-only):
- `sentence-transformers` (pulls `transformers`, `huggingface-hub`, `scipy`, `scikit-learn`)
- `torch` (CPU wheel recommended on Windows to avoid unnecessary CUDA downloads)
- `numpy`

*(Later in Step 6, `chromadb` will be added for vector storage. Before installing in Step 5B, verify Python 3.14.5 wheel compatibility for `torch` / `sentence-transformers` in `backend/venv`.)*

---

## 8. Proposed Embedding-Generation Workflow (629 Chunks)

1. **Load & Validate Input:** Read `medical_knowledge_base/chunks/chunks.json` (or `chunks.jsonl`) and verify all 629 chunks and `chunk_id`s.
2. **Load Model Locally:** Initialize `SentenceTransformer("BAAI/bge-small-en-v1.5", device="cpu")`.
3. **Batch Encode Passages:** Encode `chunk["text"]` in batches (e.g., `batch_size=16` or `32`) with `normalize_embeddings=True` and `show_progress_bar=True`. *(No passage prefix is required for BGE v1.5 documents.)*
4. **Verify Embeddings:**
   - Confirm shape is `(629, 384)`.
   - Confirm no `NaN` or `Inf` values.
   - Confirm L2 norms are `≈ 1.0` for every vector.
   - Confirm 1:1 alignment with `chunk_id`s and metadata.
5. **Persist Outputs:** Save embeddings and aligned metadata index into a dedicated `medical_knowledge_base/embeddings/` directory along with an embedding generation report.

---

## 9. Normalization Recommendation

**Yes — L2 normalization (`normalize_embeddings=True`) is strongly recommended.**
- `BAAI/bge-small-en-v1.5` is trained with cosine similarity on unit-normalized vectors.
- Unit-length vectors (`||v||₂ = 1.0`) ensure dot product equals cosine similarity, prevent vector-magnitude bias, and align directly with ChromaDB's `cosine` distance metric (`hnsw:space = "cosine"`).

---

## 10. Considerations for Future User-Query Embedding

1. **Strict Model Parity:** The chatbot query pipeline **must** use the exact same model (`BAAI/bge-small-en-v1.5`) and `normalize_embeddings=True` used to index the 629 chunks. Mixing models or normalization settings invalidates vector similarity.
2. **BGE Query Instruction Prefix:** For `BAAI/bge-small-en-v1.5`, BAAI recommends prepending `"Represent this sentence for searching relevant passages: "` to short user queries when retrieving longer passages (documents/chunks remain unprefixed). This should be applied consistently at query time and tested during retrieval validation.
3. **Singleton Model Loading:** Load the model once when the FastAPI backend starts (and keep a clean fallback if RAG is disabled or unavailable) so `/medical-chat` does not incur repeated model-load latency.
4. **Synchronous vs. Async Handling:** `medical_chat` in `backend/app/routers/medical_chat.py` is currently a synchronous `def` endpoint (FastAPI runs it in a threadpool), so calling local CPU embedding inference there will not block the main asyncio event loop.
5. **Offline Deployment:** After initial caching in Step 5B, set `local_files_only=True` (or cache path) in production so the backend never attempts external Hugging Face network calls during user requests.

---

## 11. Token-Limit & Truncation Verification (Step 5A Correction)

### Tokenizer Availability Limitation
- Neither `transformers` nor Hugging Face `tokenizers` is installed in `backend/venv` or system Python (`onnxruntime==1.32.0` is present in system Python, and `tiktoken==0.14.0` is in `backend/venv`).
- Under the assessment-only restriction (no package installs, no model downloads), the exact `BAAI/bge-small-en-v1.5` WordPiece tokenizer (`30,522`-token vocab) cannot be run directly.
- However, exact `cl100k_base` (`100,277`-token vocab), word, and character counts were measured across all **629 chunks** in `chunks/chunks.json`. Because BGE's smaller WordPiece vocabulary splits medical terminology, hyphenated terms, and numbers into **equal or more** tokens than `cl100k_base` (typically ~1.05–1.25×), `cl100k_base` serves as a **conservative lower bound** for BGE WordPiece token counts.

### Actual Chunk Length Distribution (629 Chunks)

| Metric | `cl100k_base` Tokens | Whitespace Words | Characters |
|---|---:|---:|---:|
| Minimum | 183 | 85 | 690 |
| **Average** | **677.0** | **388.3** | **3,553.0** |
| Maximum | 1,421 | 640 | 20,324 |

- **Chunks > 512 `cl100k_base` tokens:** **`545 / 629` (`86.6%`)**
- **Chunks > 450 `cl100k_base` tokens:** **`563 / 629` (`89.5%`)**
- **Chunks > 380 `cl100k_base` tokens:** **`586 / 629` (`93.2%`)**

**Conclusion:** With `BAAI/bge-small-en-v1.5` (512-token limit), **at least 86.6% (and likely ~90–93% under BGE WordPiece)** of the current 629 chunks would be truncated.

### Effect of Truncation on Medical Information Retrieval
- Truncation at 512 tokens silently discards the trailing ~20–45% of most chunks during embedding.
- In KarnaSuraksha's medical documents, **emergency warning signs, complications, medication safety cautions, and prevention checklists** frequently appear in the second half of chunks.
- If those sections are truncated from the embedding vector, user queries asking about warning signs or prevention steps will fail to retrieve the relevant chunk (even though the text exists in `chunks.json`), degrading recall on safety-critical queries.

### Option Comparison

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **1. Keep `BAAI/bge-small-en-v1.5` + Re-chunk to ~350–400 `cl100k_base` tokens (~75 overlap)** | Zero truncation; keeps fast 384-dim CPU inference (~25–60 ms/query) and ~133 MB footprint; tighter chunks improve retrieval precision | Requires re-running Step 4 chunking (~1,200–1,400 chunks total; ~1–3 min CPU batch embed) | **Most practical for this MVP** |
| **2. Switch to long-context model (`nomic-ai/nomic-embed-text-v1.5` or `Alibaba-NLP/gte-base-en-v1.5`, 8,192 tokens, 768 dims)** | Zero truncation on all 629 existing chunks without re-chunking | ~4–8× slower CPU inference on 1.70 GHz Xeon (~150–350+ ms/query); larger RAM/disk (~547 MB weights); requires `trust_remote_code=True` | **Viable fallback** if keeping current 629 chunks as-is |
| **3. Keep existing ~677-token chunks + accept 512-token truncation** | No extra work | **86.6%+** of chunks lose trailing medical content; unacceptable recall loss for warning signs/prevention | **Not advisable** |

### Python 3.14.5 Windows Compatibility Check
- **Verified locally:** `onnxruntime==1.32.0` is already installed and working on system **Python 3.14.5** (`win_amd64`), and `tiktoken==0.14.0` works in `backend/venv` (Python 3.14.5).
- **Important caveat:** Neither `torch`, `sentence-transformers`, nor `chromadb` is currently installed. Because Python 3.14.5 is very recent, `cp314-win_amd64` wheel availability for `torch` and `chromadb` (`hnswlib`, `chroma-hnswlib`) must be checked before installation in Step 5B/6. If `torch` lacks a `cp314` wheel on Windows, running `BAAI/bge-small-en-v1.5` via ONNX (`onnxruntime` / `fastembed`) or using a Python 3.11/3.12 backend environment is the cleanest fallback.

### Final Recommendation
1. **Primary Recommendation (Best Quality + Speed on Xeon E5-2609 v4):** Re-chunk the 29 cleaned documents to **`350–400` `cl100k_base` tokens** (with `~75`-token overlap) so every chunk fits comfortably under 512 WordPiece tokens, and use **`BAAI/bge-small-en-v1.5`** (`384` dims, `normalize_embeddings=True`).
2. **Alternative (If you want to keep the existing 629 chunks unchanged):** Use **`nomic-ai/nomic-embed-text-v1.5`** (`8,192`-token context window, `768` dims, or `384` via Matryoshka), accepting slower CPU query latency on the 1.70 GHz Xeon.

