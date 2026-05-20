"""Flask frontend settings, loaded from environment / .env."""

from __future__ import annotations

import os
import secrets

from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)

    # Where to reach the FastAPI backend (server-side calls).
    BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000").rstrip("/")

    # Where the *browser* can reach the backend directly (used for WebSocket only).
    PUBLIC_BACKEND_URL = (
        os.environ.get("PUBLIC_BACKEND_URL")
        or os.environ.get("BACKEND_URL", "http://localhost:8000")
    ).rstrip("/")

    # Cookies
    SESSION_COOKIE_NAME = "support_chatbot_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_COOKIES_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8     # 8 hours

    # Uploads (proxied to the backend; this only limits before the proxy hop)
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", "25")) * 1024 * 1024
