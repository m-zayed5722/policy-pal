"""LangGraph nodes for PolicyPal orchestration."""

import json
import logging
import re
from typing import Any, Dict

from app.deps import get_aoai_client, get_cosmos_db
from app.models.schemas import GraphContext, PremiumRequest, TriageRequest
from app.rag.retriever import CosmosRetriever
from app.tools.premium import calculate_premium
from app.tools.triage import triage_claim

logger = logging.getLogger(__name__)


# ============================================================================
# Intent Routing
# ============================================================================


async def route_intent(state: GraphContext) -> GraphContext:
    """
    Determine user intent from the last message.
    
    Routes to: qa | premium | triage | chat
    """
    if not state.messages:
        state.intent = "chat"
        return state

    last_message = state.messages[-1].get("content", "").lower()

    # Simple keyword-based routing
    if any(
        keyword in last_message
        for keyword in [
            "premium",
            "cost",
            "price",
            "rate",
            "how much",
            "calculate",
            "quote",
        ]
    ):
        state.intent = "premium"
    elif any(
        keyword in last_message
        for keyword in [
            "claim",
            "triage",
            "risk",
            "assess",
            "fraud",
            "review claim",
        ]
    ):
        state.intent = "triage"
    elif any(
        keyword in last_message
        for keyword in [
            "policy",
            "coverage",
            "exclusion",
            "included",
            "benefit",
            "where",
            "what does",
            "document",
        ]
    ):
        state.intent = "qa"
    else:
        state.intent = "chat"

    logger.info(f"Routed intent: {state.intent}")
    return state


# ============================================================================
# RAG Retrieval
# ============================================================================


async def retrieve_chunks(state: GraphContext) -> GraphContext:
    """
    Retrieve relevant chunks from Cosmos DB using vector search.
    """
    if not state.messages:
        return state

    query = state.messages[-1].get("content", "")
    db = await get_cosmos_db()
    retriever = CosmosRetriever(db)

    try:
        results = await retriever.search(
            query=query,
            k=6,
            tenant_id=state.tenant_id,
            filters=state.filters,
        )

        state.retrieved = results
        logger.info(f"Retrieved {len(results)} chunks for query")

    except Exception as e:
        logger.error(f"Retrieval failed: {e}", exc_info=True)
        state.retrieved = []

    return state


# ============================================================================
# Tool Execution
# ============================================================================


async def tool_premium(state: GraphContext) -> GraphContext:
    """
    Execute premium calculation tool.
    
    Attempts to extract parameters from user message or uses defaults.
    """
    last_message = state.messages[-1].get("content", "")

    # Simple extraction (in production, use LLM function calling)
    age = _extract_number(last_message, r"age[\s:]*(\d+)", default=35)
    coverage = _extract_number(
        last_message, r"(?:coverage|amount)[\s:]*\$?([\d,]+)", default=250000
    )
    is_smoker = "smoker" in last_message.lower() or "smoke" in last_message.lower()

    # Extract policy type
    policy_type = "Life"  # Default
    for ptype in ["Life", "Auto", "Home", "Health"]:
        if ptype.lower() in last_message.lower():
            policy_type = ptype
            break

    request = PremiumRequest(
        age=age,
        is_smoker=is_smoker,
        coverage_amount=coverage,
        policy_type=policy_type,
    )

    try:
        result = await calculate_premium(request)
        state.tool_results["premium"] = result.model_dump()
        logger.info(f"Premium calculation: {result.adjusted_premium}")
    except Exception as e:
        logger.error(f"Premium tool failed: {e}", exc_info=True)
        state.tool_results["premium"] = {"error": str(e)}

    return state


async def tool_triage(state: GraphContext) -> GraphContext:
    """
    Execute claim triage tool.
    
    Attempts to extract claim details from user message.
    """
    last_message = state.messages[-1].get("content", "")

    # Extract claim amount
    claim_amount = _extract_number(
        last_message, r"\$?([\d,]+(?:\.\d{2})?)", default=10000
    )

    # Extract policy type
    policy_type = "Life"
    for ptype in ["Life", "Auto", "Home", "Health"]:
        if ptype.lower() in last_message.lower():
            policy_type = ptype
            break

    request = TriageRequest(
        claim_description=last_message,
        claim_amount=claim_amount,
        policy_type=policy_type,
    )

    try:
        result = await triage_claim(request)
        state.tool_results["triage"] = result.model_dump()
        logger.info(f"Claim triage: risk_score={result.risk_score}, level={result.risk_level}")
    except Exception as e:
        logger.error(f"Triage tool failed: {e}", exc_info=True)
        state.tool_results["triage"] = {"error": str(e)}

    return state


# ============================================================================
# LLM Call
# ============================================================================


async def call_llm(state: GraphContext) -> GraphContext:
    """
    Call Azure OpenAI chat completion with context.
    
    This is a non-streaming version for state updates.
    For SSE streaming, use call_llm_streaming.
    """
    # Build system message
    system_content = _build_system_message(state)

    messages = [{"role": "system", "content": system_content}]

    # Add conversation history
    for msg in state.messages:
        messages.append(msg)

    # Call AOAI
    aoai = await get_aoai_client()

    try:
        response = await aoai.chat_completion(messages=messages, temperature=0.2, stream=False)
        assistant_message = response["choices"][0]["message"]["content"]
        state.final_response = assistant_message
        logger.info(f"LLM response generated: {len(assistant_message)} chars")
    except Exception as e:
        logger.error(f"LLM call failed: {e}", exc_info=True)
        state.final_response = f"I encountered an error processing your request: {str(e)}"

    return state


async def call_llm_streaming(state: GraphContext):
    """
    Call Azure OpenAI with streaming for SSE.
    
    Yields text deltas for streaming response.
    """
    # Build system message
    system_content = _build_system_message(state)

    messages = [{"role": "system", "content": system_content}]

    # Add conversation history
    for msg in state.messages:
        messages.append(msg)

    # Call AOAI with streaming
    aoai = await get_aoai_client()

    try:
        stream = await aoai.chat_completion(messages=messages, temperature=0.2, stream=True)

        async for chunk_data in stream:
            try:
                chunk_json = json.loads(chunk_data)
                if "choices" in chunk_json and len(chunk_json["choices"]) > 0:
                    delta = chunk_json["choices"][0].get("delta", {})
                    if "content" in delta:
                        yield delta["content"]
            except json.JSONDecodeError:
                continue

    except Exception as e:
        logger.error(f"Streaming LLM call failed: {e}", exc_info=True)
        yield f"\n\n[Error: {str(e)}]"


# ============================================================================
# Helper Functions
# ============================================================================


def _build_system_message(state: GraphContext) -> str:
    """Build system message with retrieved context and tool results."""
    parts = [
        "You are PolicyPal, an AI assistant for insurance policy Q&A and claims processing.",
        "Provide accurate, helpful responses based on the context provided.",
    ]

    # Add retrieved context
    if state.retrieved:
        parts.append("\n## Retrieved Policy Documents")
        for idx, chunk in enumerate(state.retrieved[:5], 1):
            section = chunk.get("section", "Unknown")
            text = chunk.get("text", "")
            parts.append(f"\n### Source {idx}: {section}\n{text}")

    # Add tool results
    if "premium" in state.tool_results:
        premium = state.tool_results["premium"]
        if "error" not in premium:
            parts.append(
                f"\n## Premium Calculation\n"
                f"Original: ${premium['original_premium']:.2f}/mo\n"
                f"Adjusted: ${premium['adjusted_premium']:.2f}/mo\n"
                f"Delta: ${premium['premium_delta']:+.2f} ({premium['delta_percentage']:+.1f}%)\n"
                f"Reason: {premium['reason']}"
            )

    if "triage" in state.tool_results:
        triage = state.tool_results["triage"]
        if "error" not in triage:
            parts.append(
                f"\n## Claim Triage Assessment\n"
                f"Risk Score: {triage['risk_score']}/100 ({triage['risk_level']})\n"
                f"Flags: {', '.join(triage['flags']) if triage['flags'] else 'None'}\n"
                f"Recommendation: {triage['recommendation']}"
            )

    parts.append(
        "\nIf you used retrieved documents or tool results, "
        "reference them naturally in your response."
    )

    return "\n".join(parts)


def _extract_number(text: str, pattern: str, default: float) -> float:
    """Extract number from text using regex pattern."""
    match = re.search(pattern, text, re.IGNORECASE)
    if match:
        value_str = match.group(1).replace(",", "")
        try:
            return float(value_str)
        except ValueError:
            return default
    return default
