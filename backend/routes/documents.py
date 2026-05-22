"""Document upload + listing + reindex + delete."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import List

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
)
from sqlalchemy.orm import Session

import httpx
from pydantic import BaseModel, Field

from app.config import get_settings
from app.deps import get_current_user, get_db, require_admin
from models.document import Document, DocumentStatus
from models.user import User
from schemas.document import DocumentOut
from services.document_ingest import ingest_document, ingest_text, reindex_all
from services.document_loaders import supported_extensions
from services.url_loader import fetch_url, supported as url_supported
from vectorstore.chroma import delete_by_document

router = APIRouter()


class URLIngestIn(BaseModel):
    url: str = Field(min_length=10, max_length=2048)
    title: str | None = Field(default=None, max_length=255)


def _validate_upload(file: UploadFile, content: bytes) -> None:
    settings = get_settings()
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in supported_extensions():
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type {suffix!r}. Allowed: {supported_extensions()}",
        )
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB.")


@router.post("", response_model=DocumentOut, status_code=201)
def upload_document(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DocumentOut:
    settings = get_settings()
    content = file.file.read()
    _validate_upload(file, content)

    settings.upload_dir_path.mkdir(parents=True, exist_ok=True)
    safe_name = f"{int(datetime.utcnow().timestamp())}_{Path(file.filename or 'upload').name}"
    target = settings.upload_dir_path / safe_name
    target.write_bytes(content)

    doc = Document(
        filename=Path(file.filename or safe_name).name,
        storage_path=str(target),
        mime_type=file.content_type,
        size_bytes=len(content),
        upload_status=DocumentStatus.UPLOADED,
        uploaded_by_id=user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Kick off ingestion in the background.
    from database.base import SessionLocal

    def _ingest_in_bg(doc_id: int) -> None:
        with SessionLocal() as bg_db:
            ingest_document(bg_db, doc_id)

    background.add_task(_ingest_in_bg, doc.id)
    return DocumentOut.model_validate(doc)


@router.post("/url", response_model=DocumentOut, status_code=201)
def ingest_url(
    payload: URLIngestIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DocumentOut:
    """Fetch a URL and index its content as a Document.

    The actual fetch + extraction happens synchronously (so we can return a
    400 if the URL is bad), but embedding + Chroma upsert run in the
    background to keep the request short.
    """
    if not url_supported():
        raise HTTPException(
            status_code=503,
            detail="URL ingestion not available — install beautifulsoup4 + lxml.",
        )

    try:
        fetched = fetch_url(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Source returned HTTP {exc.response.status_code} for {payload.url}.",
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch URL: {exc}")

    settings = get_settings()
    settings.upload_dir_path.mkdir(parents=True, exist_ok=True)
    filename = (payload.title or fetched.title or fetched.url).strip()[:255] or fetched.url

    # Write the fetched text to disk so reindex/audit still works the same way.
    safe_name = f"{int(datetime.utcnow().timestamp())}_url_{Path(filename).stem.replace('/', '_') or 'page'}.txt"
    target = settings.upload_dir_path / safe_name
    target.write_text(fetched.text, encoding="utf-8")

    doc = Document(
        filename=filename,
        storage_path=str(target),
        mime_type="text/html",
        size_bytes=fetched.size_bytes,
        upload_status=DocumentStatus.UPLOADED,
        uploaded_by_id=user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    text_for_bg = fetched.text
    from database.base import SessionLocal

    def _ingest_in_bg(doc_id: int, text: str) -> None:
        with SessionLocal() as bg_db:
            ingest_text(bg_db, doc_id, text)

    background.add_task(_ingest_in_bg, doc.id, text_for_bg)
    return DocumentOut.model_validate(doc)


@router.get("", response_model=List[DocumentOut])
def list_documents(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    status_filter: str | None = Query(default=None, alias="status"),
) -> List[DocumentOut]:
    q = db.query(Document)
    if status_filter:
        q = q.filter(Document.upload_status == status_filter)
    return [DocumentOut.model_validate(d) for d in q.order_by(Document.created_at.desc()).all()]


@router.post("/{doc_id}/reindex", response_model=DocumentOut)
def reindex_document(
    doc_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> DocumentOut:
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    ingest_document(db, doc.id)
    db.refresh(doc)
    return DocumentOut.model_validate(doc)


@router.post("/reindex-all")
def reindex_everything(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    return {"reindexed": reindex_all(db)}


@router.delete("/{doc_id}", status_code=204)
def delete_document(
    doc_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        delete_by_document(doc.id)
    except Exception:  # noqa: BLE001
        pass
    try:
        Path(doc.storage_path).unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass
    db.delete(doc)
    db.commit()
