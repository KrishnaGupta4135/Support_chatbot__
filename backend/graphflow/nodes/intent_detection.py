"""Try Rasa first; fall back to LLM-based intent classification."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.logger import get_logger
from graphflow.state import ChatState
from models.intent import Intent
from services.llm import chat_complete
from services.rasa_client import parse_message

logger = get_logger("graphflow.intent")


def _llm_classify(message: str, db: Session) -> tuple[str, float]:
    """Ask the LLM to pick an intent from the admin-defined list (or 'other')."""
    intents: List[Intent] = db.query(Intent).all()
    if not intents:
        return "other", 0.5

    catalog = [
        {"name": i.name, "description": i.description or "", "examples": i.training_examples or []}
        for i in intents
    ]
    system = (
        "You are an intent classifier for a customer-support chatbot. "
        "Given the user message and a catalog of intents (name + description + examples), "
        "respond with strict JSON: {\"intent\": <name or 'other'>, \"confidence\": <0..1>}. "
        "Pick 'other' if no intent fits well."
    )
    payload = {"message": message, "intents": catalog}
    try:
        raw = chat_complete(
            db,
            [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload)},
            ],
            response_format={"type": "json_object"},
            temperature=0.0,
        )
        data = json.loads(raw)
        return str(data.get("intent") or "other"), float(data.get("confidence") or 0.0)
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM intent classification failed: %s", exc)
        return "other", 0.0


def make_intent_detection_node(db: Session):
    def _node(state: ChatState) -> Dict[str, Any]:
        if state.get("error"):
            return {}
        message = state["message"]

        rasa = parse_message(message)
        if rasa is not None and rasa.intent:
            return {
                "intent": rasa.intent,
                "intent_confidence": float(rasa.confidence),
                "intent_source": "rasa",
                "entities": rasa.entities,
            }

        intent, confidence = _llm_classify(message, db)
        return {
            "intent": intent,
            "intent_confidence": confidence,
            "intent_source": "llm",
            "entities": [],
        }

    return _node


# Module-level placeholder so ``from .intent_detection import intent_detection_node`` works.
# The actual graph wires the DB-bound version via make_intent_detection_node().
def intent_detection_node(state: ChatState) -> Dict[str, Any]:
    """Stub — real wiring happens via make_intent_detection_node(db)."""
    raise RuntimeError("Use make_intent_detection_node(db) when building the graph.")
