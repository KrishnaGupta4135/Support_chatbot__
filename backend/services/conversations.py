"""Conversation + message persistence helpers."""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy import func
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


def list_user_conversations(
    db: Session, *, user_id: int, limit: int = 100
) -> List[dict]:
    """Return conversation summaries (most recent first) for sidebar listing.

    Each entry includes a derived ``title`` (first user message, truncated) and
    the most recent message preview.
    """
    convs = (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .all()
    )
    if not convs:
        return []

    first_user_msgs: dict[int, str] = {}
    last_msgs: dict[int, tuple] = {}
    counts: dict[int, int] = {}
    for c in convs:
        first_row = (
            db.query(Message.content)
            .filter(
                Message.conversation_id == c.id,
                Message.sender_type == MessageSender.USER,
            )
            .order_by(Message.id.asc())
            .first()
        )
        if first_row:
            first_user_msgs[c.id] = first_row[0]
        last_row = (
            db.query(Message.content, Message.timestamp)
            .filter(Message.conversation_id == c.id)
            .order_by(Message.id.desc())
            .first()
        )
        if last_row:
            last_msgs[c.id] = (last_row[0], last_row[1])
        counts[c.id] = (
            db.query(func.count(Message.id))
            .filter(Message.conversation_id == c.id)
            .scalar()
            or 0
        )

    out: List[dict] = []
    for c in convs:
        first_msg = first_user_msgs.get(c.id) or ""
        title = (first_msg.strip().splitlines()[0] if first_msg else "New chat")
        if len(title) > 60:
            title = title[:57].rstrip() + "…"
        if not title:
            title = "New chat"
        last_content, last_at = last_msgs.get(c.id, (None, None))
        preview = (last_content or "").strip().replace("\n", " ")
        if len(preview) > 120:
            preview = preview[:117] + "…"
        out.append(
            {
                "id": c.id,
                "session_id": c.session_id,
                "status": c.status,
                "title": title,
                "last_message": preview or None,
                "last_message_at": last_at,
                "message_count": counts.get(c.id, 0),
                "created_at": c.created_at,
                "updated_at": c.updated_at,
            }
        )
    return out
