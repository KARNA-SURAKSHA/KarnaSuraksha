# KarnaSuraksha RAG — Step 6C: Medical Knowledge Retrieval Quality Evaluation

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Vector Store:** `medical_knowledge_base/vector_store/chroma_db/` (Collection: `karnasuraksha_medical_knowledge`, `1,146` chunks across `29` documents)  
**Embedding Model:** `BAAI/bge-small-en-v1.5` (local ONNX Runtime `CPUExecutionProvider`, `384`-d, CLS pooling, L2-normalized)

---

## 1. Methodology

1. **Test Dataset (`retrieval_test_questions.json`):** Created **28 realistic citizen health-awareness questions** (`Q01`–`Q28`) covering all **13 required topic areas**, with expected `document_id`s and topic keywords grounded strictly in `document_index.csv` and `chunks_v2/chunks.json`.
2. **Query Embedding Parity:** Encoded all 28 queries using the exact same local `BAAI/bge-small-en-v1.5` ONNX model (`tokenizer.json`, `max_length=512`, CLS pooling, L2 normalization) without modifying any stored document embeddings.
3. **Query-Format Comparison:** Tested both:
   - **Mode A (Instructed — Official BGE v1.5 format):** `"Represent this sentence for searching relevant passages: " + query`
   - **Mode B (Plain Query):** unprefixed `query`
4. **Retrieval & Metrics (`retrieval_test_results.json`):** Queried ChromaDB (`n_results=10`, `embedding_function=None`), recording rank, `chunk_id`, `document_id`, `source_filename`, cosine distance, and text preview, and evaluated **Hit@3**, **Hit@5**, **Hit@10**, **Precision@5**, **Document Recall@5**, and **MRR@10**.

---

## 2. Aggregate Evaluation Results (28 Questions)

| Metric | Mode A: Instructed BGE v1.5 *(Official)* | Mode B: Plain Query |
|---|---:|---:|
| Total questions evaluated | 28 | 28 |
| Avg query embedding latency (CPU) | **10.3 ms** | **10.1 ms** |
| **Hit@3** (expected doc in Top 3) | **28 / 28 (`100.0%`)** | **28 / 28 (`100.0%`)** |
| **Hit@5** (expected doc in Top 5) | **28 / 28 (`100.0%`)** | **28 / 28 (`100.0%`)** |
| **Hit@10** (expected doc in Top 10) | **28 / 28 (`100.0%`)** | **28 / 28 (`100.0%`)** |
| **Mean Precision@5** | **`0.771`** | `0.764` |
| **Mean Document Recall@5** | `0.780` | `0.780` |
| **MRR@10** | `0.911` | `0.911` |

### Query-Format Comparison Verdict
- Both formats achieved `100.0%` Hit@3/5/10 and `0.911` MRR@10 (`22/28` queries returned an expected document at Rank #1).
- **Mode A (Instructed BGE v1.5)** achieved higher Mean Precision@5 (`0.771` vs `0.764`), outperforming plain queries on `Q09`, `Q18`, and `Q27` (while plain queries scored higher on `Q03` and `Q19`). Using the official BGE v1.5 query instruction `"Represent this sentence for searching relevant passages: "` is recommended for production queries.

---

## 3. Per-Question Summary (Mode A — Instructed BGE v1.5)

| QID | Topic Area | Expected Docs | Top-1 Retrieved | Top-1 Dist | Hit@3 | Hit@5 | P@5 |
|---|---|---|---|---:|---|---|---:|
| Q01 | Dengue symptoms & warning signs | DOC001, DOC008, DOC009 | DOC001 | 0.1636 | Yes | Yes | 1.0 |
| Q02 | Dengue spread & breeding prevention | DOC001, DOC010 | DOC010 | 0.1753 | Yes | Yes | 0.8 |
| Q03 | Malaria symptoms & prevention | DOC002, DOC010 | DOC018 | 0.2541 | Yes | Yes | 0.6 |
| Q04 | Malaria control & strategies | DOC002, DOC010 | DOC002 | 0.2500 | Yes | Yes | 1.0 |
| Q05 | Typhoid transmission & symptoms | DOC007 | DOC007 | 0.1755 | Yes | Yes | 0.8 |
| Q06 | Typhoid water & food prevention | DOC007, DOC011 | DOC011 | 0.1931 | Yes | Yes | 1.0 |
| Q07 | Chikungunya joint pain & warnings | DOC003 | DOC003 | 0.1456 | Yes | Yes | 0.8 |
| Q08 | Influenza symptoms & high-risk | DOC004, DOC014 | DOC004 | 0.1563 | Yes | Yes | 0.8 |
| Q09 | COVID-19 emergency symptoms | DOC006, DOC009 | DOC006 | 0.1931 | Yes | Yes | 0.6 |
| Q10 | Tuberculosis symptoms & treatment | DOC005 | DOC005 | 0.1303 | Yes | Yes | 1.0 |
| Q11 | Mosquito breeding elimination | DOC010, DOC018 | DOC010 | 0.1755 | Yes | Yes | 0.8 |
| Q12 | Personal mosquito protection | DOC010, DOC001 | DOC003 | 0.2484 | Yes | Yes | 0.6 |
| Q13 | Safe drinking water methods | DOC011, DOC007 | DOC011 | 0.1585 | Yes | Yes | 0.8 |
| Q14 | Food hygiene practices | DOC011, DOC012 | DOC025 | 0.2536 | Yes | Yes | 0.8 |
| Q15 | Handwashing timing & soap | DOC012, DOC013 | DOC012 | 0.1815 | Yes | Yes | 1.0 |
| Q16 | Sanitation & waste disposal | DOC012, DOC016 | DOC012 | 0.2206 | Yes | Yes | 0.8 |
| Q17 | Respiratory prevention in crowds | DOC014, DOC004, DOC006 | DOC014 | 0.1973 | Yes | Yes | 0.8 |
| Q18 | Cough/fever precautions | DOC014, DOC013 | DOC006 | 0.1883 | Yes | Yes | 0.6 |
| Q19 | Community health surveillance | DOC015, DOC019 | DOC015 | 0.1576 | Yes | Yes | 0.2 |
| Q20 | Community participation & rural PHC | DOC016, DOC017, DOC015 | DOC016 | 0.2073 | Yes | Yes | 0.8 |
| Q21 | Antenatal care & pregnancy nutrition | DOC022, DOC020 | DOC022 | 0.2041 | Yes | Yes | 0.8 |
| Q22 | Child immunization & growth monitoring | DOC022, DOC020 | DOC024 | 0.2331 | Yes | Yes | 0.8 |
| Q23 | Balanced healthy diet | DOC025, DOC021 | DOC025 | 0.1558 | Yes | Yes | 0.8 |
| Q24 | Physical activity & checkups | DOC026, DOC024, DOC028 | DOC026 | 0.2219 | Yes | Yes | 1.0 |
| Q25 | Oral & dental hygiene | DOC027 | DOC027 | 0.1380 | Yes | Yes | 0.8 |
| Q26 | Basic first aid (burns, cuts, fainting) | DOC023 | DOC023 | 0.1458 | Yes | Yes | 1.0 |
| Q27 | Emergency hospital symptoms | DOC009, DOC008 | DOC009 | 0.1726 | Yes | Yes | 0.8 |
| Q28 | Seasonal & emergency preparedness | DOC018, DOC019 | DOC018 | 0.1631 | Yes | Yes | 0.8 |

---

## 4. Weaknesses, Redundancy & Knowledge-Base Gaps Identified

1. **Consecutive Chunk Overlap Redundancy (`24 / 28` queries = `85.7%`):**  
   Because chunks share a 70-token overlap, Top-5 results frequently include 2–3 consecutive chunks from the same document (e.g., `DOC010_CHUNK_0001`, `0002`, `0003`). While this preserves context, passing raw Top-5 to the LLM can crowd out complementary documents unless de-duplicated or capped per document during future RAG integration.
2. **Low Precision@5 on `Q19` (`P@5 = 0.2`):**  
   `DOC015_CHUNK_0000` (Community Health Surveillance) ranked #1 (`dist=0.1576`), but ranks #2–#5 pulled `DOC029` (Communicable vs NCD), `DOC013`, and `DOC020` due to shared public-health surveillance vocabulary.
3. **Malaria Citizen-Level Clinical Gap (`Q03`):**  
   `DOC002` (`WHO World Malaria Report 2024`, 750 chunks) is an epidemiological/programmatic report, not a citizen-facing symptom & home-care pamphlet. For `Q03`, `DOC018_CHUNK_0001` and `DOC010_CHUNK_0002` supplied general mosquito-borne symptom/prevention guidance, while `DOC002_CHUNK_0280` covered rural endemic transmission. Adding a concise Malaria Clinical & Symptom Awareness document later would strengthen citizen Q&A.
4. **Rank-1 Cross-Topic Overlaps (`Q12`, `Q14`, `Q18`, `Q22`):**  
   In these 4 queries, Rank #1 came from a closely related document (`DOC003` Chikungunya for mosquito bite prevention, `DOC025` Nutrition for food hygiene, `DOC006` COVID-19 for cough precautions, `DOC024` Health Screening for child checkups) while the primary expected document appeared at Rank #2.

---

## 5. Recommendations (For Future Step 7 Integration — Not Yet Implemented)

1. **Use Official BGE Query Prefix:** Prepend `"Represent this sentence for searching relevant passages: "` to all live user queries.
2. **Retrieve Top-6 to Top-8, Then Diversity-Filter to Top-4:** When injecting context into Groq's prompt, fetch `n_results=8` and optionally cap consecutive chunks or merge adjacent chunks from the same document to maximize coverage while staying within prompt token budgets.
3. **Distance Thresholding:** Apply a cosine-distance cutoff (e.g., `<= 0.35–0.40`) so off-topic or non-medical queries do not inject irrelevant medical chunks.
4. **Optional Knowledge-Base Addition:** Consider adding a citizen-facing Malaria Symptoms & Prevention guide in a future KB update to complement `DOC002`.

---

## 6. Saved Evaluation Artifacts

- `medical_knowledge_base/metadata/retrieval_test_questions.json` (28 questions + labels)
- `medical_knowledge_base/metadata/retrieval_test_results.json` (full Top-10 results for both Mode A and Mode B)
- `medical_knowledge_base/metadata/retrieval_evaluation_report.md` (this report)
