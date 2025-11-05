"""LangGraph state machine for PolicyPal."""

import logging
from typing import Literal

from langgraph.graph import END, StateGraph

from app.graph.nodes import (
    call_llm,
    retrieve_chunks,
    route_intent,
    tool_premium,
    tool_triage,
)
from app.models.schemas import GraphContext

logger = logging.getLogger(__name__)


def create_graph() -> StateGraph:
    """
    Create LangGraph state machine for PolicyPal.
    
    Flow:
    1. route_intent → determine user intent
    2. Based on intent:
       - qa → retrieve_chunks → call_llm
       - premium → tool_premium → call_llm
       - triage → tool_triage → call_llm
       - chat → call_llm
    3. END
    """
    # Create graph with GraphContext state
    workflow = StateGraph(GraphContext)

    # Add nodes
    workflow.add_node("route_intent", route_intent)
    workflow.add_node("retrieve_chunks", retrieve_chunks)
    workflow.add_node("tool_premium", tool_premium)
    workflow.add_node("tool_triage", tool_triage)
    workflow.add_node("call_llm", call_llm)

    # Set entry point
    workflow.set_entry_point("route_intent")

    # Add conditional edges from route_intent
    def route_after_intent(state: GraphContext) -> Literal["retrieve_chunks", "tool_premium", "tool_triage", "call_llm"]:
        """Route to appropriate node based on intent."""
        intent = state.intent or "chat"

        if intent == "qa":
            return "retrieve_chunks"
        elif intent == "premium":
            return "tool_premium"
        elif intent == "triage":
            return "tool_triage"
        else:
            return "call_llm"

    workflow.add_conditional_edges(
        "route_intent",
        route_after_intent,
        {
            "retrieve_chunks": "retrieve_chunks",
            "tool_premium": "tool_premium",
            "tool_triage": "tool_triage",
            "call_llm": "call_llm",
        },
    )

    # All paths converge to call_llm, then END
    workflow.add_edge("retrieve_chunks", "call_llm")
    workflow.add_edge("tool_premium", "call_llm")
    workflow.add_edge("tool_triage", "call_llm")
    workflow.add_edge("call_llm", END)

    return workflow.compile()


# Singleton graph instance
_graph = None


def get_graph() -> StateGraph:
    """Get or create graph instance."""
    global _graph
    if _graph is None:
        _graph = create_graph()
        logger.info("LangGraph compiled and ready")
    return _graph
