"""Generate the assistant reply with retrieved context + canned-response template."""

from __future__ import annotations

import time
from typing import Any, Dict, List

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
)
from sqlalchemy.orm import Session

from app.logger import get_logger
from graphflow.state import ChatState
from models.intent import Intent
from services.llm import chat_complete

logger = get_logger("graphflow.llm")

_NO_ANSWER_MARKERS = ("i don't know", "i do not know", "cannot help", "no information", "not sure")


def _build_messages(state: ChatState, intent_template: str | None) -> List[Dict[str, str]]:
    """Assemble the OpenAI message list using LangChain message types.

    The node assembles ``BaseMessage`` objects (so prompt construction is
    explicit and inspectable in the LangSmith trace) and then serialises to
    the dict form ``services.llm.chat_complete`` expects.
    """
    sources_text = ""
    for i, hit in enumerate(state.get("retrieved") or [], start=1):
        sources_text += f"\n[{i}] (score={hit['score']:.3f}, file={hit.get('filename')})\n{hit['text']}\n"

    system_parts = [
        "You are Retriva, the AI assistant for Retriva customer support.",
        "Be concise, accurate, and grounded in the retrieved knowledge passages.",
        "If the passages don't answer the question, say so and offer escalation.",
        "Reference order numbers and tracking IDs verbatim when present in context.",
        "Reply length: <= 250 words. Never invent account-specific facts.",
    ]

    summary = (state.get("summary") or "").strip()
    if summary:
        system_parts.append(
            "Conversation summary so far (older turns, may be incomplete):\n" + summary
        )

    if intent_template:
        system_parts.append(
            f"User intent: '{state.get('intent')}'. Response template:\n{intent_template}"
        )

    if sources_text:
        system_parts.append("Knowledge passages:\n" + sources_text)

    messages: List[BaseMessage] = [SystemMessage(content="\n\n".join(system_parts))]

    for turn in state.get("history") or []:
        role = (turn.get("role") or "").lower()
        content = (turn.get("content") or "").strip()
        if not content:
            continue
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role in ("assistant", "bot"):
            messages.append(AIMessage(content=content))

    messages.append(HumanMessage(content=state["message"]))

    # Serialize for the OpenAI client wrapper.
    serialised: List[Dict[str, str]] = []
    for m in messages:
        if isinstance(m, SystemMessage):
            role = "system"
        elif isinstance(m, AIMessage):
            role = "assistant"
        else:
            role = "user"
        serialised.append({"role": role, "content": str(m.content)})
    return serialised


def make_llm_response_node(db: Session):
    def _node(state: ChatState) -> Dict[str, Any]:
        if state.get("error"):
            return {}

        # Pull intent's canned response template, if any.
        intent_template = None
        intent_name = state.get("intent")
        if intent_name and intent_name != "other":
            row = db.query(Intent).filter(Intent.name == intent_name).first()
            if row and row.response_template:
                intent_template = row.response_template

        start = time.perf_counter()
        try:
            text = chat_complete(db, _build_messages(state, intent_template))
        except Exception as exc:  # noqa: BLE001
            logger.exception("LLM response failed: %s", exc)
            return {
                "response": "I'm having trouble reaching the language model. Let me connect you to a human agent.",
                "needs_escalation": True,
                "response_time_ms": int((time.perf_counter() - start) * 1000),
            }
        elapsed_ms = int((time.perf_counter() - start) * 1000)

        lower = text.lower()
        bot_signaled_no_answer = any(marker in lower for marker in _NO_ANSWER_MARKERS)

        return {
            "response": text,
            "response_time_ms": elapsed_ms,
            "sources": state.get("retrieved") or [],
            "debug": {
                **(state.get("debug") or {}),
                "bot_signaled_no_answer": bot_signaled_no_answer,
            },
        }

    return _node


def llm_response_node(state: ChatState) -> Dict[str, Any]:
    raise RuntimeError("Use make_llm_response_node(db) when building the graph.")
