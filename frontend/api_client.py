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
        if isinstance(body, dict):
            detail = body.get("detail") or body.get("message") or str(body)
        else:
            detail = str(body)
    except ValueError:
        detail = resp.text or resp.reason
    raise BackendError(str(detail)[:500], status_code=resp.status_code, payload=detail)


def _safe_request(method: str, path: str, **kwargs) -> requests.Response:
    """Wrap ``requests.request`` so connection/timeout errors become BackendError."""
    url = _base_url() + path
    kwargs.setdefault("timeout", DEFAULT_TIMEOUT)
    try:
        return requests.request(method, url, **kwargs)
    except requests.exceptions.ConnectionError as exc:
        raise BackendError(
            "Cannot reach the backend at " + url + ". Is uvicorn running on port 8000?",
            status_code=502,
            payload=str(exc),
        ) from exc
    except requests.exceptions.Timeout as exc:
        raise BackendError("Backend timed out.", status_code=504, payload=str(exc)) from exc
    except requests.exceptions.RequestException as exc:
        raise BackendError(f"Request failed: {exc}", status_code=502, payload=str(exc)) from exc


def get(path: str, *, params: Optional[Mapping[str, Any]] = None) -> Any:
    return _handle(_safe_request("GET", path, headers=_headers(), params=params))


def post(path: str, *, json: Optional[Mapping[str, Any]] = None) -> Any:
    return _handle(_safe_request("POST", path, headers=_headers(), json=json))


def put(path: str, *, json: Optional[Mapping[str, Any]] = None) -> Any:
    return _handle(_safe_request("PUT", path, headers=_headers(), json=json))


def patch(path: str, *, json: Optional[Mapping[str, Any]] = None) -> Any:
    return _handle(_safe_request("PATCH", path, headers=_headers(), json=json))


def delete(path: str) -> Any:
    return _handle(_safe_request("DELETE", path, headers=_headers()))


def upload_file(path: str, *, filename: str, content_type: str, data: bytes) -> Any:
    files = {"file": (filename, data, content_type or "application/octet-stream")}
    headers = _headers()
    headers.pop("Accept", None)
    return _handle(_safe_request("POST", path, headers=headers, files=files, timeout=120))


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
