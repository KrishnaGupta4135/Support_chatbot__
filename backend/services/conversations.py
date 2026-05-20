"""Conversation + message persistence helpers."""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from models.conversation import Conversation, ConversationStatus
from models.message import Message, MessageSender


def get_or_create_conversation(
    db: Session, *, session_id: str, user_id: Optional[int]
) -> Conversation:
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if conv is None:
        conv = Conversation(session_id=session_id, user_id=user_id)
        db.add(conv)
        db.commit()
        db.refresh(conv)
    return conv


def append_message(
    db: Session,
    *,
    conversation_id: int,
    sender_type: MessageSender,
    content: str,
    sender_id: Optional[int] = None,
    intent: Optional[str] = None,
    confidence: Optional[float] = None,
    response_time_ms: Optional[int] = None,
) -> Message:
    msg = Message(
        conversation_id=conversation_id,
        sender_type=sender_type,
        sender_id=sender_id,
        content=content,
        intent=intent,
        confidence=confidence,
        response_time_ms=response_time_ms,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def list_messages(db: Session, conversation_id: int, limit: int = 200) -> List[Message]:
    return (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.timestamp.asc())
        .limit(limit)
        .all()
    )


def mark_escalated(db: Session, conversation: Conversation) -> None:
    conversation.status = ConversationStatus.ESCALATED
    db.commit()


def mark_assigned(db: Session, conversation: Conversation, agent_id: int) -> None:
    conversation.status = ConversationStatus.HANDLED_BY_AGENT
    conversation.assigned_agent_id = agent_id
    db.commit()
