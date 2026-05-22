"""Shared graph state for the chat workflow."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict


class RetrievedChunkDict(TypedDict, total=False):
    text: str
    score: float
    document_id: int
    filename: str


class HistoryTurn(TypedDict):
    """A serialised LangChain message tuple kept on the graph state.

    We use the dict form (not the BaseMessage object) so the state stays
    JSON-serializable for any future LangGraph checkpointer.
    """

    role: str  # "user" | "assistant" | "system"
    content: str


class ChatState(TypedDict, total=False):
    # Input
    session_id: str
    user_id: Optional[int]
    message: str
    language: Optional[str]

    # Memory (populated by history_loader_node)
    history: List[HistoryTurn]      # most-recent N turns, oldest first
    summary: Optional[str]          # rolling summary of older turns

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
