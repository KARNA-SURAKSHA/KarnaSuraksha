"""Standalone test script for Step 7B: RagRetrievalService.

Runs the 8 required citizen health queries, edge-case checks (empty/whitespace),
and a repeatability check without calling Groq or touching chatbot routes.
"""

import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.rag_retrieval_service import (  # noqa: E402
    RagRetrievalService,
    get_rag_retrieval_service,
    retrieve_medical_knowledge,
)

TEST_QUERIES = [
    "What are the warning signs of dengue?",
    "How can malaria be prevented?",
    "What causes typhoid?",
    "How can we prevent mosquito breeding?",
    "Why is handwashing important?",
    "What are the precautions for respiratory infections?",
    "What are the basic nutrition recommendations?",
    "What should we do during a public-health emergency?",
]


def main() -> None:
    print("=" * 74)
    print("KarnaSuraksha — Step 7B: Standalone RAG Retrieval Service Test")
    print("=" * 74)

    t_init = time.perf_counter()
    svc = get_rag_retrieval_service()
    status = svc.get_status()
    init_ms = (time.perf_counter() - t_init) * 1000
    print(f"Service status : {status}")
    print(f"Init time      : {init_ms:.1f} ms")
    assert status["ready"] is True, f"Service not ready: {status}"
    assert status["indexed_chunks"] == 1146

    # 1. Test all 8 required queries
    for idx, q in enumerate(TEST_QUERIES, start=1):
        t0 = time.perf_counter()
        results = retrieve_medical_knowledge(q)
        elapsed_ms = (time.perf_counter() - t0) * 1000

        print(f"\n[{idx}/8] Query: {q}")
        print(f"Results: {len(results)} | Time: {elapsed_ms:.1f} ms")
        assert len(results) == 5, f"Expected 5 results, got {len(results)}"

        for rank, item in enumerate(results, start=1):
            preview = item["text"][:120].replace("\n", " ")
            print(
                f"  #{rank} | {item['chunk_id']} | {item['document_id']} | "
                f"dist={item['distance']:.6f} | p.{item['page_reference']} | "
                f"{item['document_title']} | {preview}..."
            )

    # 2. Repeatability check
    print("\n--- Repeatability Check ---")
    r1 = retrieve_medical_knowledge(TEST_QUERIES[0])
    r2 = retrieve_medical_knowledge(TEST_QUERIES[0])
    assert [(x["chunk_id"], x["distance"]) for x in r1] == [
        (x["chunk_id"], x["distance"]) for x in r2
    ], "Repeated query returned inconsistent results!"
    print("Repeatability PASSED: identical chunk IDs and distances across runs.")

    # 3. Error-handling checks (empty query + missing path)
    print("\n--- Error-Handling Checks ---")
    assert retrieve_medical_knowledge("") == []
    assert retrieve_medical_knowledge("   ") == []
    broken_svc = RagRetrievalService(model_dir=Path("nonexistent_model_dir"))
    assert broken_svc.retrieve("What are the warning signs of dengue?") == []
    assert broken_svc.get_status()["ready"] is False
    print("Error-handling PASSED: empty queries and missing model/DB degrade safely to [].")
    print("\nAll Step 7B standalone tests PASSED.")


if __name__ == "__main__":
    main()
