"""Thin server-side HTTP client for the FastAPI backend.

The JWT lives in the Flask session (HttpOnly cookie). Every helper here
attaches the bearer token when present and returns parsed JSON. Errors are
raised as ``BackendError`` so view code can render a friendly flash.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Tuple

import requests
from flask import current_app, session

DEFAULT_TIMEOUT = 30


class BackendError(Exception):
    def __init__(self, message: str, status_code: int = 500, payload: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


def _base_url() -> str:
    return current_app.config["BACKEND_URL"]


def _headers(extra: Optional[Mapping[str, str]] = None) -> dict[str, str]:
    h: dict[str, str] = {"Accept": "application/json"}
    token = session.get("access_token")
    if token:
        h["Authorization"] = f"Bearer {token}"
    if extra:
        h.update(extra)
    return h


def _handle(resp: requests.Response) -> Any:
    if 200 <= resp.status_code < 300:
        if resp.status_code == 204 or not resp.content:
            return None
        try:
            return resp.json()
        except ValueError:
            return resp.text
    detail = ""
    try:
        body = resp.json()
        detail = body.get("detail") or body.get("message") or str(body)
    except ValueError:
        detail = resp.text or resp.reason
    raise BackendError(str(detail)[:500], status_code=resp.status_code, payload=detail)


def get(path: str, *, params: Optional[Mapping[str, Any]] = None) -> Any:
    resp = requests.get(
        _base_url() + path, headers=_headers(), params=params, timeout=DEFAULT_TIMEOUT
    )
    return _handle(resp)


def post(path: str, *, json: Optional[Mapping[str, Any]] = None) -> Any:
    resp = requests.post(
        _base_url() + path, headers=_headers(), json=json, timeout=DEFAULT_TIMEOUT
    )
    return _handle(resp)


def put(path: str, *, json: Optional[Mapping[str, Any]] = None) -> Any:
    resp = requests.put(
        _base_url() + path, headers=_headers(), json=json, timeout=DEFAULT_TIMEOUT
    )
    return _handle(resp)


def patch(path: str, *, json: Optional[Mapping[str, Any]] = None) -> Any:
    resp = requests.patch(
        _base_url() + path, headers=_headers(), json=json, timeout=DEFAULT_TIMEOUT
    )
    return _handle(resp)


def delete(path: str) -> Any:
    resp = requests.delete(_base_url() + path, headers=_headers(), timeout=DEFAULT_TIMEOUT)
    return _handle(resp)


def upload_file(path: str, *, filename: str, content_type: str, data: bytes) -> Any:
    files = {"file": (filename, data, content_type or "application/octet-stream")}
    headers = _headers()
    headers.pop("Accept", None)
    resp = requests.post(_base_url() + path, headers=headers, files=files, timeout=120)
    return _handle(resp)


def login(email: str, password: str) -> Tuple[dict, dict]:
    """Authenticate, fetch /me, and stash everything in the Flask session."""
    tokens = post("/api/auth/login", json={"email": email, "password": password})
    session["access_token"] = tokens["access_token"]
    session["refresh_token"] = tokens["refresh_token"]
    me = get("/api/auth/me")
    session["user"] = me
    return tokens, me


def logout() -> None:
    for key in ("access_token", "refresh_token", "user"):
        session.pop(key, None)


def current_user() -> Optional[dict]:
    return session.get("user")
