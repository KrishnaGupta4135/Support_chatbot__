"""Generate the assistant reply with retrieved context + canned-response template."""

from __future__ import annotations

import time
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.logger import get_logger
from graphflow.state import ChatState
from models.intent import Intent
from services.llm import chat_complete

logger = get_logger("graphflow.llm")

_NO_ANSWER_MARKERS = ("i don't know", "i do not know", "cannot help", "no information", "not sure")


def _build_messages(state: ChatState, intent_template: str | None) -> List[Dict[str, str]]:
    sources_text = ""
    for i, hit in enumerate(state.get("retrieved") or [], start=1):
        sources_text += f"\n[{i}] (score={hit['score']:.3f}, file={hit.get('filename')})\n{hit['text']}\n"

    history = state.get("history") or []

    system_parts = [
        "You are a helpful, concise customer-support assistant.",
        "Use the retrieved knowledge passages whenever they answer the user's question.",
        "If the passages do not contain the answer, say you don't know and suggest escalation.",
        "Keep replies under 250 words. Never invent facts about the user's account.",
    ]
    if intent_template:
        system_parts.append(
            f"The user's intent is '{state.get('intent')}'. Suggested response template:\n{intent_template}"
        )
    if sources_text:
        system_parts.append("Knowledge passages:\n" + sources_text)

    messages: List[Dict[str, str]] = [{"role": "system", "content": "\n\n".join(system_parts)}]
    messages.extend(
        {"role": h["role"], "content": h["content"]}
        for h in history
        if h.get("role") in ("user", "assistant") and h.get("content")
    )
    messages.append({"role": "user", "content": state["message"]})
    return messages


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
