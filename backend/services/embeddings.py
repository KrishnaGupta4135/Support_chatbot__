"""OpenAI embeddings. Hugging Face / sentence-transformers are NOT used."""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.logger import get_logger
from services.llm import build_openai_client

logger = get_logger("services.embeddings")


def embed_texts(texts: List[str], db: Optional[Session] = None) -> List[List[float]]:
    """Embed a batch of texts using the configured OpenAI embedding model."""
    if not texts:
        return []
    client = build_openai_client(db)
    settings = get_settings()
    cleaned = [t.replace("\x00", " ").strip() or " " for t in texts]
    resp = client.embeddings.create(model=settings.openai_embedding_model, input=cleaned)
    return [item.embedding for item in resp.data]


def embed_single(text: str, db: Optional[Session] = None) -> List[float]:
    out = embed_texts([text], db=db)
    return out[0] if out else []
