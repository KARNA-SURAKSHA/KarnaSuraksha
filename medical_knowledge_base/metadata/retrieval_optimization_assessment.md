# KarnaSuraksha RAG — Step 6D: Retrieval Optimization Assessment

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Scope:** Evaluation only (no ChromaDB, embedding, chunk, or application code changes)

---

## 1. Baseline & Strategies Evaluated

Evaluated across all **28 test questions** (`retrieval_test_questions.json`) using the official instructed `BAAI/bge-small-en-v1.5` query format (`"Represent this sentence for searching relevant passages: " + query`) against `karnasuraksha_medical_knowledge` (`1,146` chunks, `29` documents):

- **Strategy A (Baseline):** Standard Top-5 retrieval (`n_results=5`).
- **Strategy B:** Retrieve Top-10 candidates, select at most **2 chunks per `document_id`** (`k=5`).
- **Strategy C:** Retrieve Top-10 candidates, select at most **1 chunk per `document_id`** (`k=5`).
- **Strategy D:** Retrieve Top-10 candidates, select 5 chunks via **Maximal Marginal Relevance (MMR, `λ = 0.7`)** using stored 384-d vectors.

---

## 2. Quantitative Comparison

| Strategy | Hit@3 | Hit@5 | Precision@5 | Doc Recall@5 | MRR@5 | Avg Unique Docs | Adjacent-Redundant Queries | Queries Losing Expected Doc vs. A |
|---|---|---|---:|---:|---:|---:|---|---:|
| **A: Standard Top-5 (Baseline)** | **28/28 (100.0%)** | **28/28 (100.0%)** | **0.771** | 0.780 | **0.911** | 2.57 | 24/28 (85.7%) | 0 (baseline) |
| **B: Top-10 → Max 2/doc** | 28/28 (100.0%) | 28/28 (100.0%) | 0.571 | 0.798 | 0.911 | 3.32 | 18/28 (64.3%) | 0 |
| **C: Top-10 → Max 1/doc** | 28/28 (100.0%) | 28/28 (100.0%) | 0.507 | **0.887** | 0.911 | **4.18** | **8/28 (28.6%)** | 0 |
| **D: Top-10 → MMR (`λ=0.7`)** | 28/28 (100.0%) | 28/28 (100.0%) | 0.707 | 0.744 | 0.911 | 2.79 | 19/28 (67.9%) | **3** (`Q17`, `Q22`, `Q27`) |

---

## 3. Key Findings & Representative Examples

### Why Aggressive Document Caps (B & C) Hurt Precision@5
- Most disease-specific guides in the knowledge base (`DOC003`–`DOC019`, `DOC021`–`DOC029`) are concise **4–7 chunk documents**.
- For single-disease questions (e.g., Chikungunya `Q07`, TB `Q10`, First Aid `Q26`), **3–4 chunks from the same guide** are genuinely needed to cover symptoms, warning signs, and prevention.
- Capping at **1/doc (C)** or **2/doc (B)** forces the remaining Top-5 slots to pull lower-ranked chunks from *other* documents, dropping Precision@5 from **`0.771` → `0.571` (B) / `0.507` (C)** even though Document Recall@5 rises.
- **Example `Q12` (Personal mosquito protection):**
  - **A:** `DOC003_CHUNK_0002` (`0.2484`), `DOC010_CHUNK_0001` (`0.2795`), `DOC010_CHUNK_0002` (`0.2906`), `DOC010_CHUNK_0003` (`0.3184`), `DOC013_CHUNK_0003` (`0.3253`) — captures all 3 relevant `DOC010` mosquito-prevention chunks.
  - **C:** Drops `DOC010_CHUNK_0002` and `0003` in favor of `DOC018_CHUNK_0000` (`0.3352`) and `DOC014_CHUNK_0003` (`0.3451`, respiratory prevention — off-topic!).

### Why MMR (`λ=0.7`, Strategy D) Lost Expected Documents
- MMR penalized chunks from documents already represented in the selected set, causing **3 queries** to lose an expected document present in Baseline A (`Q17` lost `DOC006`, `Q22` lost `DOC022`, `Q27` lost `DOC008`), lowering Document Recall@5 (`0.780 → 0.744`).

### Example `Q19` (Community Health Surveillance)
- Both **A** and **B** returned `DOC015_CHUNK_0000` (`0.1576`) at Rank #1 followed by `DOC029`/`DOC013`/`DOC020`; **C** brought `DOC019_CHUNK_0000` (`0.2530`) into Rank #5.

---

## 4. Retrieval Configuration Assessment

1. **Candidate Retrieval Size (`n_results`):** **`8`–`10` candidates** is fast in ChromaDB and provides sufficient headroom if distance filtering or soft deduplication is applied.
2. **Final Context Chunk Count:** **`4`–`5` chunks** (`~1,250–1,600` BGE tokens) fits comfortably inside the Groq prompt alongside `SYSTEM_PROMPT`, conversation history, and `home_relief_context`.
3. **Maximum Chunks per Source Document:** Strict `1/doc` or `2/doc` caps are **not recommended** for this corpus because they degrade Precision@5 on 4–7 chunk disease guides. **Standard Top-5** (or a **soft cap of `3/doc`** when `n_results=8–10`) preserves single-disease depth while preventing a 750-chunk document (`DOC002`) from monopolizing all 5 slots.
4. **Similarity-Distance Threshold Trade-Offs:**
   Observed cosine distances across Top-10 results (`28` queries):
   - **Expected-doc chunks (`n=167`):** `min=0.1189`, `median=0.2570`, `p90=0.3132`, `max=0.3524`
   - **Non-expected chunks (`n=113`):** `min=0.1850`, `median=0.2807`, `p90=0.3413`, `max=0.3734`
   - Because expected and non-expected distributions overlap between `0.185` and `0.352`, a **tight** cutoff (e.g., `0.25`) would discard roughly half of genuinely relevant chunks. A **loose guardrail** (`~0.40–0.45`, above the `0.3524` observed max for relevant chunks) is only justified to reject completely off-topic/non-medical queries.
5. **Metadata Filters:** Useful **only** when an explicit, unambiguous category/document filter is known; risky as a hard filter for symptom queries (e.g., `"fever and joint pain"` spans both `DOC001` Dengue and `DOC003` Chikungunya).

---

## 5. Knowledge-Base Gap: Malaria Citizen-Awareness Document

- **Observed Gap:** `DOC002` (`WHO World Malaria Report 2024`, `750` chunks) is a global epidemiological and programmatic surveillance report, **not** a citizen-friendly symptom or clinical-awareness guide. When `Q03` asked about *malaria symptoms and family protection*, `DOC002_CHUNK_0280` returned rural endemic transmission statistics while `DOC018` and `DOC010` supplied general mosquito-borne guidance.
- **Recommended Addition (for a future KB update):** A concise **Malaria Clinical Overview, Symptoms, and Prevention Guidelines** document matching `DOC003`–`DOC007`, covering:
  - Cause & transmission (*Plasmodium* parasites via female *Anopheles* mosquitoes)
  - Common symptoms (cyclical fever, chills, sweating, headache, muscle aches, nausea)
  - Severe/emergency warning signs (altered consciousness, seizures, severe anemia, jaundice, breathing difficulty)
  - Importance of prompt diagnostic testing (RDT/microscopy) and completing prescribed treatment
  - Prevention (insecticide-treated bed nets, indoor residual spraying, eliminating stagnant water)

---

## 6. Recommended Retrieval Configuration for Step 7

| Parameter | Recommended Setting |
|---|---|
| Query format | Official BGE v1.5 prefix (`"Represent this sentence for searching relevant passages: " + query`) |
| Candidate retrieval | `n_results = 8` (cosine distance) |
| Selection rule | Top-`5` with **soft cap of `3` chunks per `document_id`** (preserves single-disease precision `~0.77` while preventing 5-slot monopoly by large reports) |
| Off-topic guardrail | Optional loose cosine-distance ceiling (`0.42–0.45`) to avoid injecting irrelevant chunks on non-medical queries |
| Metadata filtering | Disabled by default for open citizen queries |
