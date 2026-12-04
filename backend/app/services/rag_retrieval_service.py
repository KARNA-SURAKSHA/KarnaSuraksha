"""Standalone local RAG retrieval service for KarnaSuraksha.

Loads the local BAAI/bge-small-en-v1.5 ONNX model and persistent ChromaDB
collection once via thread-safe singleton initialization, embeds citizen
queries locally on CPU, and returns top-k ranked medical passages with source
metadata.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

logger = logging.getLogger(__name__)

# ── Paths & Configuration ─────────────────────────────────────────────────────
BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent

MODEL_DIR = BACKEND_DIR / "models" / "bge-small-en-v1.5"
TOKENIZER_PATH = MODEL_DIR / "tokenizer.json"
ONNX_MODEL_PATH = MODEL_DIR / "onnx" / "model.onnx"

CHROMA_DIR = PROJECT_ROOT / "medical_knowledge_base" / "vector_store" / "chroma_db"
COLLECTION_NAME = "karnasuraksha_medical_knowledge"

BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
MAX_SEQ_LENGTH = 512
EMBEDDING_DIM = 384

DEFAULT_CANDIDATE_K = 8
DEFAULT_FINAL_K = 5
DEFAULT_MAX_PER_DOC = 3


class RagRetrievalService:
    """Thread-safe singleton service for local BGE query embedding and ChromaDB search."""

    def __init__(
        self,
        model_dir: Path = MODEL_DIR,
        chroma_dir: Path = CHROMA_DIR,
        collection_name: str = COLLECTION_NAME,
    ) -> None:
        self.model_dir = Path(model_dir)
        self.tokenizer_path = self.model_dir / "tokenizer.json"
        self.onnx_model_path = self.model_dir / "onnx" / "model.onnx"
        self.chroma_dir = Path(chroma_dir)
        self.collection_name = collection_name

        self._lock = threading.Lock()
        self._initialized = False
        self._init_error: Optional[str] = None

        self._tokenizer: Optional[Tokenizer] = None
        self._session: Optional[ort.InferenceSession] = None
        self._input_names: set[str] = set()
        self._client: Optional[Any] = None
        self._collection: Optional[Any] = None

    def _ensure_initialized(self) -> bool:
        """Lazy-load tokenizer, ONNX session, and ChromaDB collection once."""
        if self._initialized:
            return self._init_error is None

        with self._lock:
            if self._initialized:
                return self._init_error is None

            try:
                if not self.tokenizer_path.is_file():
                    raise FileNotFoundError("BGE tokenizer file is missing.")
                if not self.onnx_model_path.is_file():
                    raise FileNotFoundError("BGE ONNX model file is missing.")
                if not self.chroma_dir.is_dir():
                    raise FileNotFoundError("ChromaDB persistence directory is missing.")

                tok = Tokenizer.from_file(str(self.tokenizer_path))
                tok.enable_truncation(max_length=MAX_SEQ_LENGTH)

                sess = ort.InferenceSession(
                    str(self.onnx_model_path),
                    providers=["CPUExecutionProvider"],
                )
                input_names = {inp.name for inp in sess.get_inputs()}

                client = chromadb.PersistentClient(path=str(self.chroma_dir))
                existing = [c.name for c in client.list_collections()]
                if self.collection_name not in existing:
                    raise RuntimeError(
                        f"ChromaDB collection '{self.collection_name}' was not found."
                    )
                collection = client.get_collection(
                    name=self.collection_name,
                    embedding_function=None,
                )

                self._tokenizer = tok
                self._session = sess
                self._input_names = input_names
                self._client = client
                self._collection = collection
                self._init_error = None
                self._initialized = True
                logger.info(
                    "RAG retrieval service initialized (collection=%s, count=%d).",
                    self.collection_name,
                    collection.count(),
                )
                return True
            except Exception as exc:
                self._init_error = type(exc).__name__
                self._initialized = True
                logger.exception("Failed to initialize RAG retrieval service: %s", exc)
                return False

    def embed_query(self, query: str) -> Optional[List[float]]:
        """Encode a citizen query into a 384-d L2-normalized BGE embedding."""
        if not isinstance(query, str) or not query.strip():
            return None

        if not self._ensure_initialized():
            return None

        assert self._tokenizer is not None and self._session is not None

        try:
            prefixed = BGE_QUERY_PREFIX + query.strip()
            enc = self._tokenizer.encode(prefixed, add_special_tokens=True)

            feeds: Dict[str, np.ndarray] = {
                "input_ids": np.array([enc.ids], dtype=np.int64),
                "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
            }
            if "token_type_ids" in self._input_names:
                feeds["token_type_ids"] = np.array([enc.type_ids], dtype=np.int64)

            outputs = self._session.run(None, feeds)
            cls_vec = outputs[0][:, 0, :].astype(np.float32)

            if cls_vec.shape != (1, EMBEDDING_DIM):
                raise RuntimeError(f"Unexpected embedding shape: {cls_vec.shape}")

            norm = float(np.linalg.norm(cls_vec))
            if norm == 0.0 or not np.isfinite(norm):
                raise RuntimeError("Non-finite or zero-norm query embedding produced.")

            norm_vec = cls_vec / norm
            if not np.all(np.isfinite(norm_vec)):
                raise RuntimeError("Query embedding contains non-finite values.")

            return norm_vec[0].tolist()
        except Exception as exc:
            logger.exception("Query embedding failed: %s", exc)
            return None

    @staticmethod
    def _select_with_soft_doc_cap(
        candidates: List[Dict[str, Any]],
        top_k: int,
        max_per_doc: int,
    ) -> List[Dict[str, Any]]:
        """Preserve ranking order while applying a soft per-document chunk cap."""
        if max_per_doc <= 0:
            return candidates[:top_k]

        selected: List[Dict[str, Any]] = []
        selected_ids: set[str] = set()
        doc_counts: Dict[str, int] = {}

        for item in candidates:
            doc_id = item.get("document_id") or ""
            if doc_counts.get(doc_id, 0) < max_per_doc:
                selected.append(item)
                selected_ids.add(item["chunk_id"])
                doc_counts[doc_id] = doc_counts.get(doc_id, 0) + 1
            if len(selected) >= top_k:
                break

        # Soft cap: backfill in original rank order if fewer than top_k were selected
        if len(selected) < top_k:
            for item in candidates:
                if item["chunk_id"] not in selected_ids:
                    selected.append(item)
                    selected_ids.add(item["chunk_id"])
                if len(selected) >= top_k:
                    break

        return selected

    def retrieve(
        self,
        query: str,
        top_k: int = DEFAULT_FINAL_K,
        candidate_k: int = DEFAULT_CANDIDATE_K,
        max_per_doc: int = DEFAULT_MAX_PER_DOC,
    ) -> List[Dict[str, Any]]:
        """Retrieve up to `top_k` relevant medical chunks for a user question."""
        if not isinstance(query, str) or not query.strip():
            return []

        if not self._ensure_initialized() or self._collection is None:
            return []

        query_vec = self.embed_query(query)
        if query_vec is None:
            return []

        n_candidates = max(candidate_k, top_k)
        try:
            raw = self._collection.query(
                query_embeddings=[query_vec],
                n_results=n_candidates,
                include=["distances", "documents", "metadatas"],
            )
        except Exception as exc:
            logger.exception("ChromaDB query failed: %s", exc)
            return []

        ids_list = (raw.get("ids") or [[]])[0]
        dists_list = (raw.get("distances") or [[]])[0]
        docs_list = (raw.get("documents") or [[]])[0]
        metas_list = (raw.get("metadatas") or [[]])[0]

        if not ids_list:
            return []

        candidates: List[Dict[str, Any]] = []
        for cid, dist, doc_text, meta in zip(ids_list, dists_list, docs_list, metas_list):
            meta = meta or {}
            record: Dict[str, Any] = {
                "chunk_id": meta.get("chunk_id") or cid,
                "document_id": meta.get("document_id"),
                "document_title": meta.get("document_title") or meta.get("source_filename"),
                "source_filename": meta.get("source_filename"),
                "category": meta.get("source_category"),
                "topic": meta.get("topic") or meta.get("document_title"),
                "page_reference": meta.get("page_reference"),
                "publisher_or_source": meta.get("publisher_or_source"),
                "text": doc_text or "",
                "distance": round(float(dist), 6),
            }
            candidates.append(record)

        return self._select_with_soft_doc_cap(
            candidates=candidates,
            top_k=top_k,
            max_per_doc=max_per_doc,
        )

    def get_status(self) -> Dict[str, Any]:
        """Return non-sensitive initialization status for diagnostics."""
        ready = self._ensure_initialized()
        count = 0
        if ready and self._collection is not None:
            try:
                count = self._collection.count()
            except Exception:
                count = 0
        return {
            "ready": ready,
            "error": self._init_error,
            "collection_name": self.collection_name,
            "indexed_chunks": count,
            "embedding_dim": EMBEDDING_DIM,
        }


_default_service: Optional[RagRetrievalService] = None
_service_lock = threading.Lock()


def get_rag_retrieval_service() -> RagRetrievalService:
    """Return the process-wide singleton RagRetrievalService instance."""
    global _default_service
    if _default_service is None:
        with _service_lock:
            if _default_service is None:
                _default_service = RagRetrievalService()
    return _default_service


def retrieve_medical_knowledge(
    query: str,
    top_k: int = DEFAULT_FINAL_K,
    candidate_k: int = DEFAULT_CANDIDATE_K,
    max_per_doc: int = DEFAULT_MAX_PER_DOC,
) -> List[Dict[str, Any]]:
    """Convenience function to retrieve medical knowledge chunks via the singleton."""
    return get_rag_retrieval_service().retrieve(
        query=query,
        top_k=top_k,
        candidate_k=candidate_k,
        max_per_doc=max_per_doc,
    )
