"""End-to-end ingestion: load → chunk → OpenAI-embed → store in ChromaDB."""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import List

from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy.orm import Session

from app.config import get_settings
from app.logger import get_logger
from models.document import Document, DocumentStatus
from services.document_loaders import load_document_text
from services.embeddings import embed_texts
from vectorstore.chroma import delete_by_document, upsert_chunks

logger = get_logger("services.document_ingest")


def _split_text(text: str) -> List[str]:
    settings = get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return [c for c in splitter.split_text(text) if c.strip()]


def ingest_document(db: Session, document_id: int) -> Document:
    """
    Ingest a previously-uploaded ``Document`` row.

    Updates ``upload_status`` and ``chunk_count`` and persists chunk vectors
    to ChromaDB. Errors are caught and recorded on the row.
    """
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise ValueError(f"Document {document_id} not found.")

    doc.upload_status = DocumentStatus.PROCESSING
    doc.error = None
    db.commit()

    try:
        text = load_document_text(Path(doc.storage_path))
        if not text or not text.strip():
            raise RuntimeError("No text could be extracted from the document.")

        chunks = _split_text(text)
        if not chunks:
            raise RuntimeError("Document yielded no chunks after splitting.")

        embeddings = embed_texts(chunks, db=db)
        if len(embeddings) != len(chunks):
            raise RuntimeError("Embedding count did not match chunk count.")

        # Replace any prior vectors for this document, then upsert fresh ones.
        delete_by_document(doc.id)

        ids = [f"doc-{doc.id}-chunk-{i}-{uuid.uuid4().hex[:8]}" for i in range(len(chunks))]
        metadatas = [
            {"document_id": doc.id, "filename": doc.filename, "chunk_index": i}
            for i in range(len(chunks))
        ]
        upsert_chunks(ids=ids, texts=chunks, embeddings=embeddings, metadatas=metadatas)

        doc.chunk_count = len(chunks)
        doc.upload_status = DocumentStatus.INDEXED
        doc.indexed_at = datetime.utcnow()
        db.commit()
        logger.info("Indexed document %s with %d chunks.", doc.filename, len(chunks))
        return doc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Ingestion failed for document %s: %s", doc.filename, exc)
        doc.upload_status = DocumentStatus.FAILED
        doc.error = str(exc)[:1000]
        db.commit()
        return doc


def reindex_all(db: Session) -> int:
    """Re-run ingestion for every document. Returns the count processed."""
    count = 0
    for doc in db.query(Document).all():
        ingest_document(db, doc.id)
        count += 1
    return count


def ingest_text(db: Session, document_id: int, text: str) -> Document:
    """Ingest a Document whose source is in-memory text (e.g. a fetched URL).

    Mirrors :func:`ingest_document` but skips the file-system load step so
    callers don't need to write a temp file just to re-read it.
    """
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise ValueError(f"Document {document_id} not found.")

    doc.upload_status = DocumentStatus.PROCESSING
    doc.error = None
    db.commit()

    try:
        if not text or not text.strip():
            raise RuntimeError("No text to ingest.")

        chunks = _split_text(text)
        if not chunks:
            raise RuntimeError("Text yielded no chunks after splitting.")

        embeddings = embed_texts(chunks, db=db)
        if len(embeddings) != len(chunks):
            raise RuntimeError("Embedding count did not match chunk count.")

        delete_by_document(doc.id)

        ids = [f"doc-{doc.id}-chunk-{i}-{uuid.uuid4().hex[:8]}" for i in range(len(chunks))]
        metadatas = [
            {"document_id": doc.id, "filename": doc.filename, "chunk_index": i}
            for i in range(len(chunks))
        ]
        upsert_chunks(ids=ids, texts=chunks, embeddings=embeddings, metadatas=metadatas)

        doc.chunk_count = len(chunks)
        doc.upload_status = DocumentStatus.INDEXED
        doc.indexed_at = datetime.utcnow()
        db.commit()
        logger.info("Indexed text-source document %s with %d chunks.", doc.filename, len(chunks))
        return doc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Text ingestion failed for document %s: %s", doc.filename, exc)
        doc.upload_status = DocumentStatus.FAILED
        doc.error = str(exc)[:1000]
        db.commit()
        return doc
