"""Persist the user message + bot reply to the database."""

from __future__ import annotations

from typing import Any, Dict

from sqlalchemy.orm import Session

from app.logger import get_logger
from graphflow.state import ChatState
from models.message import MessageSender
from services.conversations import append_message, get_or_create_conversation, mark_escalated

logger = get_logger("graphflow.memory")


def make_memory_node(db: Session):
    def _node(state: ChatState) -> Dict[str, Any]:
        # If the input was rejected upstream, nothing to persist.
        if state.get("error") and not state.get("response"):
            return {}

        conv = get_or_create_conversation(
            db, session_id=state["session_id"], user_id=state.get("user_id")
        )
        conv.last_intent = state.get("intent")
        conv.language = state.get("language")
        db.commit()

        append_message(
            db,
            conversation_id=conv.id,
            sender_type=MessageSender.USER,
            sender_id=state.get("user_id"),
            content=state["message"],
        )
        bot_msg = append_message(
            db,
            conversation_id=conv.id,
            sender_type=MessageSender.BOT,
            content=state.get("response") or "",
            intent=state.get("intent"),
            confidence=state.get("intent_confidence"),
            response_time_ms=state.get("response_time_ms"),
        )

        if state.get("needs_escalation"):
            mark_escalated(db, conv)

        return {
            "debug": {
                **(state.get("debug") or {}),
                "conversation_id": conv.id,
                "bot_message_id": bot_msg.id,
            }
        }

    return _node


def memory_node(state: ChatState) -> Dict[str, Any]:
    raise RuntimeError("Use make_memory_node(db) when building the graph.")
