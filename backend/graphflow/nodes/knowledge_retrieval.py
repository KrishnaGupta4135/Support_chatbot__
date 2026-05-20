"""Embed the user message and pull the top-K chunks from ChromaDB."""

from __future__ import annotations

from typing import Any, Dict

from sqlalchemy.orm import Session

from app.config import get_settings
from app.logger import get_logger
from graphflow.state import ChatState
from services.embeddings import embed_single
from vectorstore.chroma import query_similar

logger = get_logger("graphflow.retrieval")


def make_knowledge_retrieval_node(db: Session):
    def _node(state: ChatState) -> Dict[str, Any]:
        if state.get("error"):
            return {}
        settings = get_settings()
        try:
            vec = embed_single(state["message"], db=db)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Embedding failed; skipping retrieval: %s", exc)
            return {"retrieved": []}

        try:
            hits = query_similar(vec, top_k=settings.rag_top_k)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Chroma query failed: %s", exc)
            return {"retrieved": []}

        retrieved = [
            {
                "text": hit.text,
                "score": hit.score,
                "document_id": (hit.metadata or {}).get("document_id"),
                "filename": (hit.metadata or {}).get("filename"),
            }
            for hit in hits
            if hit.score >= settings.rag_min_score
        ]
        logger.info("Retrieved %d chunks (top-K=%d)", len(retrieved), settings.rag_top_k)
        return {"retrieved": retrieved}

    return _node


def knowledge_retrieval_node(state: ChatState) -> Dict[str, Any]:
    raise RuntimeError("Use make_knowledge_retrieval_node(db) when building the graph.")
