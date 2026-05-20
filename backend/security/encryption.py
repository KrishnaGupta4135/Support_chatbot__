"""Symmetric encryption (Fernet) for secrets stored at rest, e.g. external API keys."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


def _fernet() -> Fernet:
    """
    Build a Fernet instance from the configured ``APP_ENCRYPTION_KEY``.

    Accepts either a real Fernet key (44 url-safe base64 chars) or any string
    (hashed to a 32-byte key). The latter is for dev convenience; production
    should always use a real key generated with ``Fernet.generate_key()``.
    """
    raw = (get_settings().app_encryption_key or "").encode("utf-8").strip()
    if len(raw) == 44:
        try:
            return Fernet(raw)
        except (ValueError, TypeError):
            pass
    # Derive a key from whatever string was provided.
    digest = hashlib.sha256(raw or b"insecure-dev-key").digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_text(plain: str) -> str:
    return _fernet().encrypt(plain.encode("utf-8")).decode("utf-8")


def decrypt_text(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Failed to decrypt: invalid token or wrong APP_ENCRYPTION_KEY.") from exc
