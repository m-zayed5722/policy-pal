"""Tests for claim triage tool."""

import pytest

from app.models.schemas import TriageRequest
from app.tools.triage import triage_claim


@pytest.mark.asyncio
async def test_triage_low_risk():
    """Test low risk claim."""
    request = TriageRequest(
        claim_description="Minor fender bender with no injuries",
        claim_amount=2000,
        policy_type="Auto",
    )

    result = await triage_claim(request)

    assert result.risk_level == "LOW"
    assert 0 <= result.risk_score < 30
    assert isinstance(result.flags, list)
    assert len(result.recommendation) > 0


@pytest.mark.asyncio
async def test_triage_high_risk_fraud():
    """Test high risk claim with fraud indicators."""
    request = TriageRequest(
        claim_description="Suspicious claim with fraudulent documentation and exaggerated damage",
        claim_amount=150000,
        policy_type="Auto",
    )

    result = await triage_claim(request)

    assert result.risk_level == "HIGH"
    assert result.risk_score >= 60
    assert "fraud" in result.flags or "fraudulent" in result.flags or "suspicious" in result.flags
    assert "high_value" in result.flags


@pytest.mark.asyncio
async def test_triage_medium_risk():
    """Test medium risk claim."""
    request = TriageRequest(
        claim_description="Accident with hospitalization required",
        claim_amount=35000,
        policy_type="Health",
    )

    result = await triage_claim(request)

    assert result.risk_level in ["MEDIUM", "HIGH"]  # Could be either
    assert 20 <= result.risk_score <= 80
    assert "hospitalization" in result.flags or "accident" in result.flags


@pytest.mark.asyncio
async def test_triage_high_amount():
    """Test that high claim amounts increase risk score."""
    request_low = TriageRequest(
        claim_description="Simple claim for minor damage",
        claim_amount=5000,
        policy_type="Auto",
    )

    request_high = TriageRequest(
        claim_description="Simple claim for minor damage",
        claim_amount=200000,
        policy_type="Auto",
    )

    result_low = await triage_claim(request_low)
    result_high = await triage_claim(request_high)

    assert result_high.risk_score > result_low.risk_score
    assert "high_value" in result_high.flags


@pytest.mark.asyncio
async def test_triage_severe_medical():
    """Test severe medical claim."""
    request = TriageRequest(
        claim_description="Fatality from accident with permanent disability claimed",
        claim_amount=500000,
        policy_type="Life",
    )

    result = await triage_claim(request)

    assert result.risk_level == "HIGH"
    assert result.risk_score >= 70
    assert any(
        flag in result.flags
        for flag in ["death", "fatality", "permanent", "disability", "high_value"]
    )


@pytest.mark.asyncio
async def test_triage_flags_detected():
    """Test that specific keywords are detected as flags."""
    request = TriageRequest(
        claim_description="Emergency surgery required due to accident with litigation pending",
        claim_amount=75000,
        policy_type="Health",
    )

    result = await triage_claim(request)

    # Should detect multiple flags
    assert len(result.flags) >= 3
    assert any(
        flag in result.flags for flag in ["emergency", "surgery", "accident", "litigation"]
    )


@pytest.mark.asyncio
async def test_triage_score_capped():
    """Test that risk score is capped at 100."""
    request = TriageRequest(
        claim_description=(
            "Fraudulent claim with fake documentation, exaggerated damage, "
            "suspicious multiple claims, death, fatality, permanent disability, "
            "lawsuit, attorney dispute"
        ),
        claim_amount=1000000,
        policy_type="Life",
    )

    result = await triage_claim(request)

    assert result.risk_score <= 100
    assert result.risk_level == "HIGH"
