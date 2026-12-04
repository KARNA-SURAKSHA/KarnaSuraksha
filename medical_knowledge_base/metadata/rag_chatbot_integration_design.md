# KarnaSuraksha RAG — Step 7A: RAG Chatbot Integration Design

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Scope:** Architecture inspection & integration design only (no source code, ChromaDB, or frontend changes)

---

## 1. Existing Chatbot Architecture Findings

### Backend Flow (`backend/app/`)
1. **App Mounting (`backend/app/main.py`):** FastAPI app (`Hyperlocal Disease Surveillance API`, v1.0.0) mounts `medical_chat_router` without authentication.
2. **Router (`backend/app/routers/medical_chat.py`):**
   - **Endpoint:** `POST /medical-chat` (synchronous `def medical_chat(payload: MedicalChatRequest, db = Depends(get_db))`).
   - **Request Schema (`MedicalChatRequest`):**
     - `message: str` (`min_length=1`, `max_length=5000`)
     - `conversation: List[Dict[str, Any]]` (default `[]`)
     - `location: Optional[Dict[str, Any]]` (default `None`, expects `stateName`, `districtName`, `talukName`)
   - **Response Schema (`MedicalChatResponse`):**
     - `response: str`
     - `safety_notice: str`
     - `source: str` (`"AI Medical Information Assistant"`)
   - **Router Flow:** Strips `message` → calls `build_chat_home_relief_context(db, message)` → calls `generate_medical_response(...)` → returns `MedicalChatResponse`.
   - *Observed minor hygiene issues (untouched for now):* duplicate `Depends` and duplicate `get_db`/`build_chat_home_relief_context` imports in `medical_chat.py`; `home_relief_context` appended 3× in `medical_chat_service.py` (lines 583–585).
3. **Service (`backend/app/services/medical_chat_service.py`):**
   - **Pre-LLM Guardrail:** `looks_like_medication_request(message)` intercepts prescription/dosage queries and returns `medication_safety_response()` without calling Groq.
   - **Conversation Normalization:** `normalize_conversation()` keeps the last `12` `user`/`assistant` messages (max `5,000` chars each).
   - **Location Context:** `build_location_context(location)` adds contextual location text with explicit instruction not to infer disease presence from location alone. No `DiseaseReport` or surveillance database tables are queried.
   - **System Prompt (`SYSTEM_PROMPT`):** Enforces no diagnosis, no prescriptions/dosages, emergency escalation rules, no hallucinated facts, and **Rule 16 mandatory card format** (1–2 bold intro sentences, 4–7 `- **Short Title**: explanation` bullets, 1 closing `> ` line).
   - **LLM Call:** `Groq(api_key=GROQ_API_KEY).chat.completions.create(model="openai/gpt-oss-20b", temperature=0.2, max_tokens=700)`.
   - **Error Handling & Logging:** Prints diagnostics to stdout and returns `fallback_response()` on Groq/client errors; raises `ValueError` (mapped to HTTP 400) on empty/oversized messages.
4. **Home-Remedies Retrieval (`backend/app/services/home_relief_service.py`):**
   - `build_chat_home_relief_context(db, message)` queries SQLite home-relief tables using keyword/condition matching (`CONDITION_KEYWORDS`, `pregnancy`, `breastfeeding`, `age`) and formats `SUITABLE`, `CAUTION`, and `RESTRICTED` items into plain text injected into the system prompt.

### Frontend Integration (`src/`)
- **API Client (`src/api.js:473`):** `api.medicalChat({ message, conversation, location })` sends `POST /medical-chat`.
- **UI Components (`src/components/MedicalChatbot.jsx` & `src/pages/user/dashboard/DashboardChatbot.jsx`):**
  - Both read `response?.response || response?.message || response?.answer` and render it into styled markdown cards.
  - Neither component currently reads `safety_notice` or `source`, so **preserving `response` in `MedicalChatResponse` keeps the React frontend 100% backward compatible**.

---

## 2. Verified RAG Components

| Component | Verified Path / Value |
|---|---|
| Local Model & Tokenizer | `backend/models/bge-small-en-v1.5/` (`onnx/model.onnx`, `tokenizer.json`) |
| Query Embedding Config | ONNX Runtime `CPUExecutionProvider`, `max_length=512`, CLS pooling, L2-normalized (`384`-d), official prefix `"Represent this sentence for searching relevant passages: "` |
| Persistent ChromaDB | `medical_knowledge_base/vector_store/chroma_db/` |
| Collection | `karnasuraksha_medical_knowledge` (`hnsw:space = cosine`, `embedding_function=None`, `1,146` chunks, `29` docs) |
| Retrieval Settings | `n_results=8` candidates → soft cap `3` chunks per `document_id` → top `5` context chunks |
| Distance Guardrail | Provisional cosine-distance ceiling `0.42–0.45` *(provisional heuristic only, not a validated cutoff; must be tested against off-topic queries)* |

---

## 3. Proposed RAG Integration Architecture

### Intended Request Flow
```
Citizen question
  → POST /medical-chat (medical_chat.py)
  → Medication-request safety check (pre-LLM)
  → Home-relief keyword retrieval (home_relief_service.py, retained)
  → Query embedding (rag_retrieval_service.py: local BGE ONNX, singleton)
  → ChromaDB retrieval (n_results=8, soft cap 3/doc, top 5, provisional distance guardrail)
  → Context assembly + grounding instructions + SYSTEM_PROMPT (unchanged)
  → Groq LLM (openai/gpt-oss-20b)
  → MedicalChatResponse (with optional additive sources list)
  → Citizen UI
```

### Key Architectural Decisions
1. **Create a Separate Retrieval Service (`backend/app/services/rag_retrieval_service.py`):**
   - Encapsulates singleton loading of `Tokenizer`, `ort.InferenceSession`, and `chromadb.PersistentClient` (loaded once at module/startup, with thread-safe lazy fallback and graceful degradation if unavailable).
   - Keeps `medical_chat_service.py` focused on prompt assembly, safety guardrails, and Groq orchestration.
2. **Retain Home-Remedies Keyword Retrieval:**
   - Keep `build_chat_home_relief_context(db, message)` intact (fixing the accidental 3× concatenation in `medical_chat_service.py` during Step 7B).
   - Present **Knowledge Base Medical Context** first and **Home Relief Context** second (clearly labeled as separate sections), so clinical warning signs and emergency guidance from the knowledge base take priority over general home-relief notes.
3. **Grounding & Anti-Hallucination Controls:**
   - Pass retrieved chunks in a clearly delimited `[RETRIEVED MEDICAL KNOWLEDGE]` block with `[Source 1] ...`, `[Source 2] ...` headers.
   - Instruct the model (via an additive context-grounding addendum to the system message, without altering `SYSTEM_PROMPT` itself) to base medical explanations on the retrieved passages, avoid inventing statistics/dosages/facts not in the context, and state clearly when retrieved context does not cover a specific detail.
4. **Handling Empty, Low-Relevance, or Non-Medical Queries:**
   - **Non-medical queries:** Keep `SYSTEM_PROMPT` Rule 11 (politely explain chatbot scope). If all retrieved chunks exceed the provisional distance guardrail (`> 0.42–0.45`), pass **no** medical chunks to avoid misleading medical context.
   - **Empty/failed retrieval (or ChromaDB unavailable):** Log the error and fall back gracefully to the existing `SYSTEM_PROMPT` + `home_relief_context` flow rather than crashing `/medical-chat`.
5. **Preserving Safety & Surveillance Isolation:**
   - Keep `looks_like_medication_request()` before retrieval/LLM.
   - Keep `SYSTEM_PROMPT` emergency escalation and non-diagnosis rules unchanged.
   - Never query or inject `DiseaseReport` or surveillance statistics into the chatbot.

---

## 4. Source Attribution Design

- **Metadata Available in ChromaDB:** `document_title`, `source_category`, `page_reference`, `publisher_or_source`, `document_id`, `chunk_id`.
- **Attribution Rules:**
  - **Additive `sources` field** on `MedicalChatResponse` (`sources: List[MedicalSourceItem] = []` with `document_id`, `document_title`, `topic_or_category`, `page_reference`, `distance`), so existing React components continue reading `response.response` with zero breaking changes while future UI updates can render expandable source badges.
  - **Honest labeling:** Display `document_title`, `source_category`, and `p. <page_reference>` (when available). Only mention `publisher_or_source` when it is an identified publisher (e.g., `WHO`, `NCVBDC / MoHFW`, `NHM`); for educational drafts where `publisher_or_source` is `"Not identifiable from filename alone"`, **never** claim they are official WHO or government guidelines.

---

## 5. Files to Create or Modify (Planned for Step 7B)

| File | Action | Purpose |
|---|---|---|
| `backend/app/services/rag_retrieval_service.py` | **Create** | Singleton BGE ONNX query embedder + `PersistentClient` retrieval (`n_results=8`, soft cap `3/doc`, top `5`, provisional distance check, graceful error handling) |
| `backend/app/services/medical_chat_service.py` | **Modify** | Accept/retrieve RAG context, format `[RETRIEVED MEDICAL KNOWLEDGE]` block, fix 3× `home_relief_context` duplication, return response + source metadata |
| `backend/app/routers/medical_chat.py` | **Modify** | Add optional `sources` field to `MedicalChatResponse`, clean duplicate imports, pass sources from service |
| `backend/app/main.py` | **Modify (Optional)** | Warm-load `rag_retrieval_service` at FastAPI startup/lifespan so first citizen request has zero cold-start delay |
| `backend/requirements.txt` | **Modify (Later/Sync)** | Document `chromadb==1.5.9`, `onnxruntime==1.32.0`, `numpy==2.5.5`, `tokenizers==0.23.3` |

*(Frontend files `src/api.js`, `MedicalChatbot.jsx`, `DashboardChatbot.jsx` require **no mandatory changes** for backend RAG integration.)*

---

## 6. Error-Handling Strategy, Risks & Testing Plan

### Error-Handling Strategy
- **Model/ChromaDB init failure:** Log once, mark RAG retriever unavailable, and fall back to existing Groq + `home_relief_context` behavior (never return HTTP 500 just because vector store failed).
- **Per-query retrieval exception:** Catch, log traceback, proceed with empty `rag_context`.
- **Groq API failure:** Unchanged `fallback_response()`.

### Potential Risks & Mitigations
1. **Malaria citizen-symptom gap (`DOC002`):** `WHO World Malaria Report 2024` is epidemiological; until a citizen malaria guide is added, retrieval for malaria symptoms relies on `DOC010`/`DOC018`.
2. **Provisional distance guardrail (`0.42–0.45`):** Not yet validated on out-of-domain queries; must be tested in Step 7B/7C before enforcing strictly.
3. **Prompt size:** 5 chunks × ~317 tokens ≈ ~1,600 tokens + `SYSTEM_PROMPT` + `home_relief_context` + history; fits well within `openai/gpt-oss-20b` limits, but should be monitored.

### Testing Plan (For Step 7B/7C)
1. **Unit tests:** `rag_retrieval_service` returns `<= 5` chunks, respects `<= 3/doc` soft cap, handles empty/non-medical queries gracefully.
2. **Integration tests (`POST /medical-chat`):** Verify dengue, typhoid, TB, maternal health, emergency symptoms, medication-refusal guardrail, and non-medical queries preserve Rule 16 card format and return valid `sources`.
3. **Regression check:** Verify `home_relief_context` and `location` context still work and no surveillance data leaks.
