"""Minimal HTTP client for an external Rasa Open Source server.

Returns ``None`` when the server is not configured / unreachable so the
LangGraph workflow can fall back to LLM-based intent detection.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import httpx

from app.config import get_settings
from app.logger import get_logger

logger = get_logger("services.rasa_client")


@dataclass
class RasaIntentResult:
    intent: Optional[str]
    confidence: float
    entities: List[dict]


def parse_message(text: str) -> Optional[RasaIntentResult]:
    """Call ``POST /model/parse`` on the configured Rasa server."""
    settings = get_settings()
    if not settings.rasa_server_url:
        return None
    url = settings.rasa_server_url.rstrip("/") + "/model/parse"
    try:
        resp = httpx.post(
            url, json={"text": text}, timeout=settings.rasa_timeout_seconds
        )
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("Rasa parse failed: %s", exc)
        return None

    body = resp.json()
    intent = (body.get("intent") or {}).get("name")
    confidence = float((body.get("intent") or {}).get("confidence") or 0.0)
    entities = body.get("entities") or []
    return RasaIntentResult(intent=intent, confidence=confidence, entities=entities)
