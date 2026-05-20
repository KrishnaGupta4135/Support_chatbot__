"""OpenAI LLM client. Pulls API key from .env or, if present, from the
admin-configured key in the DB (encrypted). NEVER falls back to Hugging Face.
"""

from __future__ import annotations

from typing import List, Optional

from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import get_settings
from app.logger import get_logger
from services.api_keys import get_decrypted

logger = get_logger("services.llm")


def _resolve_api_key(db: Optional[Session]) -> str:
    if db is not None:
        admin_value = get_decrypted(db, "openai")
        if admin_value:
            return admin_value
    return get_settings().openai_api_key or ""


def build_openai_client(db: Optional[Session] = None) -> OpenAI:
    api_key = _resolve_api_key(db)
    if not api_key:
        raise RuntimeError(
            "No OpenAI API key configured. Set OPENAI_API_KEY in .env or via "
            "the admin API-keys panel (provider='openai')."
        )
    settings = get_settings()
    kwargs = {"api_key": api_key}
    if settings.openai_base_url:
        kwargs["base_url"] = settings.openai_base_url
    return OpenAI(**kwargs)


def chat_complete(
    db: Optional[Session],
    messages: List[dict],
    *,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    response_format: Optional[dict] = None,
) -> str:
    """Single-shot chat completion. Returns the assistant's message content."""
    settings = get_settings()
    client = build_openai_client(db)
    kwargs: dict = {
        "model": model or settings.openai_llm_model,
        "messages": messages,
        "temperature": settings.openai_temperature if temperature is None else temperature,
    }
    if response_format:
        kwargs["response_format"] = response_format
    completion = client.chat.completions.create(**kwargs)
    return (completion.choices[0].message.content or "").strip()
