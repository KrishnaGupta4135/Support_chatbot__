"""Shared graph state for the chat workflow."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict


class RetrievedChunkDict(TypedDict, total=False):
    text: str
    score: float
    document_id: int
    filename: str


class ChatState(TypedDict, total=False):
    # Input
    session_id: str
    user_id: Optional[int]
    message: str
    language: Optional[str]
    history: List[Dict[str, str]]   # [{role, content}, ...]

    # Intent
    intent: Optional[str]
    intent_confidence: float
    intent_source: str              # "rasa" | "llm" | "fallback"
    entities: List[dict]

    # Retrieval
    retrieved: List[RetrievedChunkDict]

    # Response
    response: str
    response_time_ms: int
    sources: List[RetrievedChunkDict]

    # Routing
    needs_escalation: bool
    error: Optional[str]
    debug: Dict[str, Any]
