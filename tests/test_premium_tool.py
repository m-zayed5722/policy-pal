"""Tests for premium calculation tool."""

import pytest

from app.models.schemas import PremiumRequest
from app.tools.premium import calculate_premium


@pytest.mark.asyncio
async def test_premium_basic():
    """Test basic premium calculation."""
    request = PremiumRequest(
        age=40,
        is_smoker=False,
        coverage_amount=100000,
        policy_type="Life",
    )

    result = await calculate_premium(request)

    assert result.original_premium > 0
    assert result.adjusted_premium > 0
    assert isinstance(result.premium_delta, float)
    assert isinstance(result.delta_percentage, float)
    assert len(result.reason) > 0


@pytest.mark.asyncio
async def test_premium_smoker_increase():
    """Test that smoker status increases premium."""
    request_nonsmoker = PremiumRequest(
        age=40,
        is_smoker=False,
        coverage_amount=100000,
        policy_type="Life",
    )

    request_smoker = PremiumRequest(
        age=40,
        is_smoker=True,
        coverage_amount=100000,
        policy_type="Life",
    )

    result_nonsmoker = await calculate_premium(request_nonsmoker)
    result_smoker = await calculate_premium(request_smoker)

    assert result_smoker.adjusted_premium > result_nonsmoker.adjusted_premium


@pytest.mark.asyncio
async def test_premium_age_effect():
    """Test that age affects premium for life insurance."""
    request_young = PremiumRequest(
        age=25,
        is_smoker=False,
        coverage_amount=100000,
        policy_type="Life",
    )

    request_old = PremiumRequest(
        age=60,
        is_smoker=False,
        coverage_amount=100000,
        policy_type="Life",
    )

    result_young = await calculate_premium(request_young)
    result_old = await calculate_premium(request_old)

    # Older age should have higher premium for life insurance
    assert result_old.adjusted_premium > result_young.adjusted_premium


@pytest.mark.asyncio
async def test_premium_coverage_scaling():
    """Test that premium scales with coverage amount."""
    request_low = PremiumRequest(
        age=40,
        is_smoker=False,
        coverage_amount=100000,
        policy_type="Life",
    )

    request_high = PremiumRequest(
        age=40,
        is_smoker=False,
        coverage_amount=500000,
        policy_type="Life",
    )

    result_low = await calculate_premium(request_low)
    result_high = await calculate_premium(request_high)

    # Higher coverage should have proportionally higher premium
    assert result_high.adjusted_premium > result_low.adjusted_premium
    assert result_high.adjusted_premium / result_low.adjusted_premium == pytest.approx(5.0, rel=0.1)


@pytest.mark.asyncio
async def test_premium_different_policy_types():
    """Test premium calculation for different policy types."""
    policy_types = ["Life", "Auto", "Home", "Health"]

    for ptype in policy_types:
        request = PremiumRequest(
            age=40,
            is_smoker=False,
            coverage_amount=100000,
            policy_type=ptype,
        )

        result = await calculate_premium(request)

        assert result.adjusted_premium > 0
        assert result.reason  # Should have some explanation
