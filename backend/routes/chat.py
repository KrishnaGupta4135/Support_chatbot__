"""Chat REST + WebSocket endpoints + feedback."""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.deps import get_db, get_optional_user
from app.logger import get_logger
from graphflow.graph import run_chat
from models.conversation import Conversation
from models.feedback import Feedback
from models.message import Message, MessageSender
from models.user import User
from schemas.chat import (
    ChatMessageIn,
    ChatMessageOut,
    ChatResponse,
    ConversationOut,
    FeedbackIn,
    RetrievedChunk,
)
from security.jwt import decode_token
from services.conversations import list_messages

logger = get_logger("routes.chat")
router = APIRouter()


def _build_chat_response(state: dict, db: Session) -> ChatResponse:
    debug = state.get("debug") or {}
    conv_id = debug.get("conversation_id")
    bot_msg_id = debug.get("bot_message_id")

    if conv_id is None or bot_msg_id is None:
        raise HTTPException(status_code=500, detail="Workflow did not persist conversation/message.")

    conv = db.query(Conversation).filter(Conversation.id == conv_id).first()
    bot_msg = db.query(Message).filter(Message.id == bot_msg_id).first()
    user_msg = (
        db.query(Message)
        .filter(Message.conversation_id == conv_id, Message.sender_type == MessageSender.USER)
        .order_by(Message.id.desc())
        .first()
    )

    sources = [
        RetrievedChunk(
            text=src.get("text", ""),
            score=float(src.get("score", 0.0)),
            document_id=src.get("document_id"),
            filename=src.get("filename"),
        )
        for src in (state.get("sources") or [])
    ]

    bot_out = ChatMessageOut.model_validate(bot_msg)
    bot_out.sources = sources
    return ChatResponse(
        conversation=ConversationOut.model_validate(conv),
        user_message=ChatMessageOut.model_validate(user_msg),
        bot_message=bot_out,
        needs_escalation=bool(state.get("needs_escalation")),
        debug={
            "intent_source": state.get("intent_source"),
            "intent_confidence": state.get("intent_confidence"),
            "response_time_ms": state.get("response_time_ms"),
        },
    )


@router.post("/message", response_model=ChatResponse)
def post_message(
    payload: ChatMessageIn,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> ChatResponse:
    state = run_chat(
        db,
        session_id=payload.session_id,
        message=payload.message,
        user_id=current_user.id if current_user else None,
        language=payload.language,
    )
    if state.get("error"):
        raise HTTPException(status_code=400, detail=state["error"])
    return _build_chat_response(state, db)


@router.get("/history/{session_id}", response_model=list[ChatMessageOut])
def get_history(session_id: str, db: Session = Depends(get_db)) -> list[ChatMessageOut]:
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if conv is None:
        return []
    msgs = list_messages(db, conv.id)
    return [ChatMessageOut.model_validate(m) for m in msgs]


@router.post("/feedback/{message_id}")
def post_feedback(
    message_id: int,
    payload: FeedbackIn,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> dict:
    msg = db.query(Message).filter(Message.id == message_id).first()
    if msg is None:
        raise HTTPException(status_code=404, detail="Message not found.")
    fb = Feedback(
        message_id=message_id,
        score=payload.score,
        comment=payload.comment,
        created_by_id=current_user.id if current_user else None,
    )
    db.add(fb)
    db.commit()
    return {"ok": True, "id": fb.id}


# ─────────────────────────── WebSocket ────────────────────────────
@router.websocket("/ws/{session_id}")
async def websocket_chat(websocket: WebSocket, session_id: str) -> None:
    """
    Real-time chat over WebSocket.
    Optional auth: pass ``?token=<jwt>`` to bind messages to a user.
    Each inbound text frame must be JSON: ``{"message": "..."}``.
    """
    from database.base import SessionLocal

    user_id: Optional[int] = None
    token = websocket.query_params.get("token")
    if token:
        try:
            claims = decode_token(token)
            user_id = int(claims["sub"]) if claims.get("sub") else None
        except Exception:  # noqa: BLE001
            user_id = None

    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
                message = (data.get("message") or "").strip()
            except json.JSONDecodeError:
                await websocket.send_json({"error": "Invalid JSON."})
                continue
            if not message:
                await websocket.send_json({"error": "Empty message."})
                continue

            db = SessionLocal()
            try:
                state = run_chat(
                    db, session_id=session_id, message=message, user_id=user_id
                )
                if state.get("error"):
                    await websocket.send_json({"error": state["error"]})
                    continue
                response = _build_chat_response(state, db)
                await websocket.send_json(response.model_dump(mode="json"))
            except Exception as exc:  # noqa: BLE001
                logger.exception("WS turn failed: %s", exc)
                await websocket.send_json({"error": "Internal error.", "detail": str(exc)[:300]})
            finally:
                db.close()
    except WebSocketDisconnect:
        return
