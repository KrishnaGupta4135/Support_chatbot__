"""Decide whether to escalate to a human agent and queue the conversation."""

from __future__ import annotations

from typing import Any, Dict

from app.config import get_settings
from app.logger import get_logger
from graphflow.state import ChatState
from services import agent_queue

logger = get_logger("graphflow.escalation")


def human_escalation_node(state: ChatState) -> Dict[str, Any]:
    if state.get("error"):
        return {}

    settings = get_settings()
    confidence = float(state.get("intent_confidence") or 0.0)
    bot_no_answer = bool((state.get("debug") or {}).get("bot_signaled_no_answer"))
    no_context = not (state.get("retrieved") or [])

    needs = (
        bool(state.get("needs_escalation"))
        or confidence < settings.low_confidence_threshold
        or (bot_no_answer and no_context)
    )

    if needs:
        try:
            agent_queue.enqueue(state["session_id"])
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to enqueue agent handover: %s", exc)
        nudge = "\n\nI'm escalating this to a human agent — they'll join the conversation shortly."
        response = (state.get("response") or "").rstrip()
        return {
            "needs_escalation": True,
            "response": (response + nudge).strip(),
        }
    return {"needs_escalation": False}
