"""Admin-managed external API keys. Stored encrypted (Fernet)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from models.api_key import ExternalAPIKey
from security.encryption import decrypt_text, encrypt_text


def upsert_key(db: Session, *, provider: str, value: str, label: Optional[str], created_by_id: Optional[int]) -> ExternalAPIKey:
    row = db.query(ExternalAPIKey).filter(ExternalAPIKey.provider == provider).first()
    encrypted = encrypt_text(value)
    if row is None:
        row = ExternalAPIKey(
            provider=provider,
            label=label,
            encrypted_value=encrypted,
            created_by_id=created_by_id,
        )
        db.add(row)
    else:
        row.label = label or row.label
        row.encrypted_value = encrypted
    db.commit()
    db.refresh(row)
    return row


def get_decrypted(db: Session, provider: str) -> Optional[str]:
    row = (
        db.query(ExternalAPIKey)
        .filter(ExternalAPIKey.provider == provider, ExternalAPIKey.is_active.is_(True))
        .first()
    )
    if row is None:
        return None
    try:
        return decrypt_text(row.encrypted_value)
    except ValueError:
        return None


def mark_test_result(db: Session, provider: str, ok: bool, detail: str = "") -> None:
    row = db.query(ExternalAPIKey).filter(ExternalAPIKey.provider == provider).first()
    if row is None:
        return
    row.last_test_status = "ok" if ok else f"failed: {detail}"[:32]
    row.last_test_at = datetime.utcnow()
    db.commit()


def delete_key(db: Session, provider: str) -> bool:
    row = db.query(ExternalAPIKey).filter(ExternalAPIKey.provider == provider).first()
    if row is None:
        return False
    db.delete(row)
    db.commit()
    return True
