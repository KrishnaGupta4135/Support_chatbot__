"""Validate / sanitize the incoming user message."""

from __future__ import annotations

import re
from typing import Any, Dict

from app.logger import get_logger
from graphflow.state import ChatState

logger = get_logger("graphflow.input")

_LATIN_RE = re.compile(r"[A-Za-z]")
_DEVA_RE = re.compile(r"[\u0900-\u097F]")
_HAN_RE = re.compile(r"[\u4E00-\u9FFF]")
_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")


def _detect_language(text: str) -> str:
    """Tiny, dependency-free language hint (extend as needed)."""
    if _DEVA_RE.search(text):
        return "hi"
    if _HAN_RE.search(text):
        return "zh"
    if _ARABIC_RE.search(text):
        return "ar"
    if _LATIN_RE.search(text):
        return "en"
    return "und"


def input_processing_node(state: ChatState) -> Dict[str, Any]:
    raw = state.get("message") or ""
    cleaned = raw.strip()
    if not cleaned:
        return {"error": "Empty message."}
    if len(cleaned) > 4000:
        cleaned = cleaned[:4000]

    language = state.get("language") or _detect_language(cleaned)
    logger.info("session=%s lang=%s msg=%r", state.get("session_id"), language, cleaned[:120])
    return {"message": cleaned, "language": language}
