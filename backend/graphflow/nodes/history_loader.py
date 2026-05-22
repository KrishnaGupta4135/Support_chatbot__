"""Load + summarise prior conversation turns.

Runs early in the graph and populates ``state['history']`` (recent turns kept
verbatim) and ``state['summary']`` (LLM-distilled rolling summary of older
turns). Combines two LangChain memory patterns —
``ConversationBufferWindowMemory`` for the recent window and
``ConversationSummaryMemory`` for older context — without forcing a separate
key/value store, since we already persist every message in SQL.

Why this matters: each chat turn invokes ``run_chat`` fresh, so without this
node the graph (and the LLM) only saw the current user message. Now the
LLM sees the rolling summary + last N turns, giving genuine multi-turn
context across the entire conversation.
"""

from __future__ import annotations

from typing import Any, Dict, List

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from sqlalchemy.orm import Session

from app.config import get_settings
from app.logger import get_logger
from graphflow.state import ChatState, HistoryTurn
from models.conversation import Conversation
from models.message import Message, MessageSender
from services.llm import chat_complete

logger = get_logger("graphflow.history")


def _to_basemessages(turns: List[HistoryTurn]) -> List:
    """Convert plain dict turns to LangChain ``BaseMessage`` objects."""
    out = []
    for t in turns:
        role = (t.get("role") or "").lower()
        content = t.get("content") or ""
        if not content:
            continue
        if role == "user":
            out.append(HumanMessage(content=content))
        elif role in ("assistant", "bot"):
            out.append(AIMessage(content=content))
        elif role == "system":
            out.append(SystemMessage(content=content))
    return out


def _summarise(db: Session, older_turns: List[HistoryTurn], previous_summary: str | None) -> str:
    """Roll the older turns into ``previous_summary`` using the configured LLM.

    Falls back to a deterministic concatenation if the LLM call fails so the
    graph never blocks on summarisation.
    """
    if not older_turns:
        return previous_summary or ""

    transcript = "\n".join(f"{t['role']}: {t['content']}" for t in older_turns)
    system = (
        "You roll a conversation summary forward. Output a single concise "
        "paragraph (<= 120 words) that preserves: (1) what the user is trying "
        "to accomplish, (2) any commitments or facts already shared "
        "(order numbers, emails, names, statuses), (3) anything the assistant "
        "promised to do. Do NOT invent details."
    )
    user = "Previous summary:\n" + (previous_summary or "(none)") + "\n\nNew turns:\n" + transcript

    try:
        return chat_complete(
            db,
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.0,
        ).strip()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Summary LLM call failed (%s); falling back to truncated transcript.", exc)
        truncated = transcript[-1500:]
        return ((previous_summary + "\n") if previous_summary else "") + truncated


def make_history_loader_node(db: Session):
    """Build the graph node closed over a SQLAlchemy session."""

    settings = get_settings()
    recent_n = max(1, settings.memory_recent_turns)
    summary_threshold = max(recent_n, settings.memory_summary_threshold)

    def _node(state: ChatState) -> Dict[str, Any]:
        if state.get("error"):
            return {}

        session_id = state.get("session_id")
        if not session_id:
            return {"history": [], "summary": None}

        conv = (
            db.query(Conversation)
            .filter(Conversation.session_id == session_id)
            .first()
        )
        if conv is None:
            return {"history": [], "summary": None}

        # Pull all prior persisted turns, oldest first. The just-arrived user
        # message has NOT been persisted yet (memory_node runs at the end of
        # the graph), so we don't need to filter it out.
        rows = (
            db.query(Message)
            .filter(Message.conversation_id == conv.id)
            .order_by(Message.id.asc())
            .all()
        )

        turns: List[HistoryTurn] = []
        for m in rows:
            if m.sender_type == MessageSender.USER:
                role = "user"
            elif m.sender_type in (MessageSender.BOT, MessageSender.AGENT):
                role = "assistant"
            else:
                continue
            content = (m.content or "").strip()
            if content:
                turns.append({"role": role, "content": content})

        previous_summary = (state.get("debug") or {}).get("memory_summary")

        # Decide what to summarise vs. keep verbatim.
        if len(turns) > summary_threshold:
            # Keep the last `recent_n` verbatim, summarise the rest.
            recent = turns[-recent_n:]
            older = turns[: -recent_n]
            summary = _summarise(db, older, previous_summary)
            logger.info(
                "history_loader: %d total turns → summarised %d older + kept %d recent",
                len(turns), len(older), len(recent),
            )
        else:
            recent = turns[-recent_n:] if turns else []
            summary = previous_summary

        # Convert to BaseMessages for sanity-check; we still ship the dict
        # form on the state because TypedDict cleanliness > debugger niceties.
        _ = _to_basemessages(recent)

        return {
            "history": recent,
            "summary": summary or None,
            "debug": {
                **(state.get("debug") or {}),
                "memory_total_turns": len(turns),
                "memory_recent_kept": len(recent),
                "memory_summary": summary or None,
            },
        }

    return _node


def history_loader_node(state: ChatState) -> Dict[str, Any]:
    """Stub — the graph wires the DB-bound version via ``make_history_loader_node``."""
    raise RuntimeError("Use make_history_loader_node(db) when building the graph.")
