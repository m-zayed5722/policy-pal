"""Tests for intent routing logic."""

import pytest

from app.graph.nodes import route_intent
from app.models.schemas import GraphContext


@pytest.mark.asyncio
async def test_route_intent_qa():
    """Test that policy-related queries route to 'qa'."""
    state = GraphContext(
        messages=[{"role": "user", "content": "Where is the travel exclusion stated?"}]
    )

    result = await route_intent(state)

    assert result.intent == "qa"


@pytest.mark.asyncio
async def test_route_intent_premium():
    """Test that premium-related queries route to 'premium'."""
    test_cases = [
        "How much does this policy cost?",
        "Calculate premium for $250k coverage",
        "What's the price for a 35-year-old?",
        "Quote me a rate",
    ]

    for message in test_cases:
        state = GraphContext(messages=[{"role": "user", "content": message}])
        result = await route_intent(state)
        assert result.intent == "premium", f"Failed for: {message}"


@pytest.mark.asyncio
async def test_route_intent_triage():
    """Test that claim-related queries route to 'triage'."""
    test_cases = [
        "Assess this claim for risk",
        "Triage a hospitalization claim",
        "Review claim for fraud indicators",
    ]

    for message in test_cases:
        state = GraphContext(messages=[{"role": "user", "content": message}])
        result = await route_intent(state)
        assert result.intent == "triage", f"Failed for: {message}"


@pytest.mark.asyncio
async def test_route_intent_chat():
    """Test that general queries route to 'chat'."""
    state = GraphContext(messages=[{"role": "user", "content": "Hello, how are you?"}])

    result = await route_intent(state)

    assert result.intent == "chat"


@pytest.mark.asyncio
async def test_route_intent_empty():
    """Test handling of empty messages."""
    state = GraphContext(messages=[])

    result = await route_intent(state)

    assert result.intent == "chat"
