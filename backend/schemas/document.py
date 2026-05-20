from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from models.document import DocumentStatus


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    mime_type: Optional[str] = None
    size_bytes: int
    upload_status: DocumentStatus
    chunk_count: int
    error: Optional[str] = None
    created_at: datetime
    indexed_at: Optional[datetime] = None
