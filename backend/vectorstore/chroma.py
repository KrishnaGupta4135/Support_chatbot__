"""Thin wrapper over ChromaDB.

Embeddings are computed on our side (OpenAI only) and passed to Chroma — we
never let Chroma fetch its default sentence-transformers backend.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from chromadb.config import Settings as ChromaSettings

from app.config import get_settings
from app.logger import get_logger


class _ExplicitEmbeddingsOnly(EmbeddingFunction):
    """No-op embedder that forces callers to always supply embeddings.

    This keeps Chroma from trying to download / load its default ONNX model.
    All ingestion + queries in this codebase compute vectors with OpenAI and
    pass them in explicitly via ``embeddings=`` / ``query_embeddings=``.
    """

    def __call__(self, input: Documents) -> Embeddings:  # noqa: A002
        raise RuntimeError(
            "Chroma was asked to embed text itself. This project supplies "
            "OpenAI embeddings explicitly; you must pass `embeddings=` / "
            "`query_embeddings=` to every Chroma call."
        )

logger = get_logger("vectorstore.chroma")

_client: Optional[chromadb.api.client.Client] = None


@dataclass
class SearchHit:
    text: str
    score: float
    metadata: dict


def _build_client() -> chromadb.api.client.Client:
    settings = get_settings()
    if settings.chroma_host:
        logger.info("Connecting to remote Chroma at %s:%s", settings.chroma_host, settings.chroma_port)
        return chromadb.HttpClient(
            host=settings.chroma_host,
            port=int(settings.chroma_port),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    persist_dir = str(settings.chroma_persist_dir_path)
    logger.info("Using embedded Chroma at %s", persist_dir)
    return chromadb.PersistentClient(
        path=persist_dir,
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def get_client() -> chromadb.api.client.Client:
    global _client
    if _client is None:
        _client = _build_client()
    return _client


def get_collection():
    settings = get_settings()
    return get_client().get_or_create_collection(
        name=settings.chroma_collection,
        embedding_function=_ExplicitEmbeddingsOnly(),
    )


def upsert_chunks(
    *,
    ids: List[str],
    texts: List[str],
    embeddings: List[List[float]],
    metadatas: List[dict],
) -> None:
    if not ids:
        return
    coll = get_collection()
    coll.upsert(ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas)


def query_similar(query_embedding: List[float], top_k: int = 5) -> List[SearchHit]:
    coll = get_collection()
    res = coll.query(query_embeddings=[query_embedding], n_results=top_k)
    docs = (res.get("documents") or [[]])[0]
    metadatas = (res.get("metadatas") or [[]])[0]
    distances = (res.get("distances") or [[]])[0]
    hits: List[SearchHit] = []
    for text, meta, dist in zip(docs, metadatas, distances):
        # Chroma returns L2 distance by default; convert to a 0..1 similarity score.
        score = 1.0 / (1.0 + float(dist))
        hits.append(SearchHit(text=text, score=score, metadata=meta or {}))
    return hits


def delete_by_document(document_id: int) -> None:
    coll = get_collection()
    coll.delete(where={"document_id": document_id})
