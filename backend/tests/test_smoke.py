"""Smoke tests that don't require external services.

Run from the ``backend/`` directory:

    pytest -q

These verify the schema bootstraps and the auth endpoints return the expected
HTTP status codes. Any test that needs OpenAI / ChromaDB is skipped when the
relevant env var isn't set.
"""

from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

# Make backend/ importable.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

# Force a private SQLite for the test process before anything is imported.
TEST_DB_FILE = Path(tempfile.gettempdir()) / f"chatbot_test_{uuid.uuid4().hex}.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_FILE}"
os.environ.setdefault("JWT_SECRET", "test-jwt-secret")
os.environ.setdefault("APP_ENCRYPTION_KEY", "test-encryption-key")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    # Release the SQLite file before unlinking (Windows holds open handles).
    try:
        from database.base import engine

        engine.dispose()
    except Exception:  # noqa: BLE001
        pass
    try:
        TEST_DB_FILE.unlink(missing_ok=True)
    except PermissionError:
        # Leftover temp file; the OS will clean it eventually.
        pass


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_default_admin_can_login(client: TestClient) -> None:
    r = client.post(
        "/api/auth/login", json={"email": "admin@example.com", "password": "admin123"}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert "access_token" in body and "refresh_token" in body


def test_invalid_login_rejected(client: TestClient) -> None:
    r = client.post(
        "/api/auth/login", json={"email": "admin@example.com", "password": "wrong"}
    )
    assert r.status_code == 401


def test_register_then_login(client: TestClient) -> None:
    email = f"user-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        "/api/auth/register",
        json={"name": "Test User", "email": email, "password": "password123"},
    )
    assert r.status_code == 201, r.text

    r = client.post(
        "/api/auth/login", json={"email": email, "password": "password123"}
    )
    assert r.status_code == 200, r.text


def test_chat_history_empty_for_unknown_session(client: TestClient) -> None:
    r = client.get(f"/api/chat/history/{uuid.uuid4()}")
    assert r.status_code == 200
    assert r.json() == []
