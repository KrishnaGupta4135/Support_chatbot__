from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class APIKeyIn(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    label: Optional[str] = None
    value: str = Field(min_length=1)


class APIKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider: str
    label: Optional[str] = None
    is_active: bool
    last_test_status: Optional[str] = None
    last_test_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    masked_value: str = ""

    @classmethod
    def from_orm_with_mask(cls, row, decrypted_value: str | None = None) -> "APIKeyOut":
        masked = ""
        if decrypted_value:
            masked = (
                decrypted_value[:4] + "***" + decrypted_value[-2:]
                if len(decrypted_value) > 8
                else "***"
            )
        return cls.model_validate({
            "id": row.id,
            "provider": row.provider,
            "label": row.label,
            "is_active": row.is_active,
            "last_test_status": row.last_test_status,
            "last_test_at": row.last_test_at,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
            "masked_value": masked,
        })
