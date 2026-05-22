"""Build and run the LangGraph chat workflow."""

from __future__ import annotations

from typing import Any, Dict, Optional

from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.logger import get_logger
from graphflow.nodes.history_loader import make_history_loader_node
from graphflow.nodes.human_escalation import human_escalation_node
from graphflow.nodes.input_processing import input_processing_node
from graphflow.nodes.intent_detection import make_intent_detection_node
from graphflow.nodes.knowledge_retrieval import make_knowledge_retrieval_node
from graphflow.nodes.llm_response import make_llm_response_node
from graphflow.nodes.memory import make_memory_node
from graphflow.state import ChatState

logger = get_logger("graphflow.graph")


def _route_after_input(state: ChatState) -> str:
    """Skip the rest of the pipeline if input validation failed."""
    return "memory" if state.get("error") else "load_history"


def build_graph(db: Session):
    """Compile a LangGraph for one chat turn, bound to a SQLAlchemy session.

    Flow:
        input → load_history → intent → retrieve → respond → escalate → memory → END

    ``load_history`` populates ``state['history']`` (LangChain
    ``ConversationBufferWindowMemory`` style) and ``state['summary']`` (rolling
    LLM summary of older turns) so every downstream node — and the response
    LLM in particular — sees full multi-turn context.
    """
    graph = StateGraph(ChatState)

    graph.add_node("input", input_processing_node)
    graph.add_node("load_history", make_history_loader_node(db))
    graph.add_node("intent", make_intent_detection_node(db))
    graph.add_node("retrieve", make_knowledge_retrieval_node(db))
    graph.add_node("respond", make_llm_response_node(db))
    graph.add_node("escalate", human_escalation_node)
    graph.add_node("memory", make_memory_node(db))

    graph.set_entry_point("input")
    graph.add_conditional_edges(
        "input",
        _route_after_input,
        {"load_history": "load_history", "memory": "memory"},
    )
    graph.add_edge("load_history", "intent")
    graph.add_edge("intent", "retrieve")
    graph.add_edge("retrieve", "respond")
    graph.add_edge("respond", "escalate")
    graph.add_edge("escalate", "memory")
    graph.add_edge("memory", END)

    return graph.compile()


def run_chat(
    db: Session,
    *,
    session_id: str,
    message: str,
    user_id: Optional[int] = None,
    language: Optional[str] = None,
    history: Optional[list[dict[str, str]]] = None,  # kept for backwards compatibility, ignored
) -> ChatState:
    """Run one chat turn.

    The ``history`` kwarg is now a no-op — the graph reloads recent turns
    from the DB on every invocation so memory is always in sync with what was
    actually persisted. The kwarg is preserved so existing callers don't break.
    """
    initial: Dict[str, Any] = {
        "session_id": session_id,
        "user_id": user_id,
        "message": message,
        "language": language,
        "history": [],            # filled by load_history node
        "summary": None,
        "intent_confidence": 0.0,
        "needs_escalation": False,
        "debug": {},
    }
    compiled = build_graph(db)
    final_state = compiled.invoke(initial)
    return final_state  # type: ignore[return-value]
