"""Admin-managed external API keys (OpenAI, Ollama, SMTP, ...)."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import get_db, require_admin
from models.api_key import ExternalAPIKey
from models.user import User
from schemas.api_key import APIKeyIn, APIKeyOut
from security.encryption import decrypt_text
from services import api_keys as svc

router = APIRouter()


@router.get("", response_model=List[APIKeyOut])
def list_keys(
    db: Session = Depends(get_db), _admin: User = Depends(require_admin)
) -> List[APIKeyOut]:
    rows = db.query(ExternalAPIKey).order_by(ExternalAPIKey.provider).all()
    out: list[APIKeyOut] = []
    for row in rows:
        try:
            value = decrypt_text(row.encrypted_value)
        except ValueError:
            value = None
        out.append(APIKeyOut.from_orm_with_mask(row, value))
    return out


@router.put("", response_model=APIKeyOut)
def upsert_key(
    payload: APIKeyIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> APIKeyOut:
    row = svc.upsert_key(
        db,
        provider=payload.provider,
        value=payload.value,
        label=payload.label,
        created_by_id=admin.id,
    )
    return APIKeyOut.from_orm_with_mask(row, payload.value)


@router.post("/{provider}/test")
def test_key(
    provider: str,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    if provider == "openai":
        from services.llm import build_openai_client

        try:
            client = build_openai_client(db)
            client.models.list()
            svc.mark_test_result(db, "openai", True)
            return {"ok": True}
        except Exception as exc:  # noqa: BLE001
            svc.mark_test_result(db, "openai", False, str(exc)[:60])
            raise HTTPException(status_code=400, detail=f"OpenAI test failed: {exc}") from exc
    raise HTTPException(status_code=400, detail=f"No test routine for provider {provider!r}.")


@router.delete("/{provider}", status_code=204)
def delete_key(
    provider: str,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    if not svc.delete_key(db, provider):
        raise HTTPException(status_code=404, detail="Key not found.")
