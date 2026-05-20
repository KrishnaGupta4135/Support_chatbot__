"""Live-agent handover endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.deps import get_db, require_agent_or_admin
from models.conversation import Conversation, ConversationStatus
from models.message import MessageSender
from models.user import User
from schemas.chat import ChatMessageOut, ConversationOut
from services import agent_queue
from services.conversations import append_message, list_messages, mark_assigned

router = APIRouter()


class AgentMessageIn(BaseModel):
    content: str


@router.get("/queue", response_model=List[str])
def get_queue(_user: User = Depends(require_agent_or_admin)) -> List[str]:
    return agent_queue.list_pending()


@router.post("/claim", response_model=ConversationOut)
def claim_next(
    db: Session = Depends(get_db),
    user: User = Depends(require_agent_or_admin),
) -> ConversationOut:
    session_id = agent_queue.claim_next()
    if not session_id:
        raise HTTPException(status_code=404, detail="No conversations are pending.")
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    mark_assigned(db, conv, user.id)
    return ConversationOut.model_validate(conv)


@router.get("/conversations/{session_id}/messages", response_model=List[ChatMessageOut])
def conversation_messages(
    session_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_agent_or_admin),
) -> List[ChatMessageOut]:
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return [ChatMessageOut.model_validate(m) for m in list_messages(db, conv.id)]


@router.post("/conversations/{session_id}/reply", response_model=ChatMessageOut)
def agent_reply(
    session_id: str,
    payload: AgentMessageIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_agent_or_admin),
) -> ChatMessageOut:
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if conv.assigned_agent_id is None:
        mark_assigned(db, conv, user.id)
    msg = append_message(
        db,
        conversation_id=conv.id,
        sender_type=MessageSender.AGENT,
        sender_id=user.id,
        content=payload.content,
    )
    return ChatMessageOut.model_validate(msg)


@router.post("/conversations/{session_id}/close", response_model=ConversationOut)
def close_conversation(
    session_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_agent_or_admin),
) -> ConversationOut:
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    conv.status = ConversationStatus.CLOSED
    db.commit()
    db.refresh(conv)
    agent_queue.remove(session_id)
    return ConversationOut.model_validate(conv)
