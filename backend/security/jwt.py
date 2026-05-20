"""JWT issue / decode helpers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from jose import JWTError, jwt

from app.config import get_settings

_settings = get_settings()


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _encode(claims: Dict[str, Any], expires: timedelta) -> str:
    payload = {
        **claims,
        "iat": int(_now().timestamp()),
        "exp": int((_now() + expires).timestamp()),
    }
    return jwt.encode(payload, _settings.jwt_secret, algorithm=_settings.jwt_algorithm)


def create_access_token(*, subject: str | int, role: str | None = None) -> str:
    return _encode(
        {"sub": str(subject), "type": "access", "role": role or ""},
        timedelta(minutes=_settings.jwt_access_token_ttl_minutes),
    )


def create_refresh_token(*, subject: str | int) -> str:
    return _encode(
        {"sub": str(subject), "type": "refresh"},
        timedelta(days=_settings.jwt_refresh_token_ttl_days),
    )


def decode_token(token: str) -> Dict[str, Any]:
    try:
        return jwt.decode(token, _settings.jwt_secret, algorithms=[_settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError(f"Token decode failed: {exc}") from exc
