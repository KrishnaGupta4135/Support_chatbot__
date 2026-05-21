from __future__ import annotations

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from models.conversation import ConversationStatus
from models.message import MessageSender


class ChatMessageIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1)
    language: Optional[str] = None


class RetrievedChunk(BaseModel):
    document_id: Optional[int] = None
    filename: Optional[str] = None
    text: str
    score: float


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    sender_type: MessageSender
    content: str
    intent: Optional[str] = None
    confidence: Optional[float] = None
    timestamp: datetime
    sources: List[RetrievedChunk] = []


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: str
    status: ConversationStatus
    language: Optional[str] = None
    last_intent: Optional[str] = None
    assigned_agent_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class ConversationSummary(BaseModel):
    """Lightweight listing entry shown in the sidebar."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: str
    status: ConversationStatus
    title: str  # derived from first user message
    last_message: Optional[str] = None
    last_message_at: Optional[datetime] = None
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class ChatResponse(BaseModel):
    conversation: ConversationOut
    user_message: ChatMessageOut
    bot_message: ChatMessageOut
    needs_escalation: bool = False
    debug: Optional[dict[str, Any]] = None


class FeedbackIn(BaseModel):
    score: int = Field(ge=-1, le=1)
    comment: Optional[str] = None
