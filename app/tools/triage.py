"""Claim triage and risk scoring tool."""

import logging
import re
from typing import Dict, Any

from app.models.schemas import TriageRequest, TriageResponse

logger = logging.getLogger(__name__)


# Risk keywords and their scores (0-100 scale)
RISK_KEYWORDS = {
    # High risk indicators (fraud, severity)
    "fraud": 30,
    "fraudulent": 30,
    "fake": 25,
    "false": 20,
    "exaggerated": 15,
    "suspicious": 20,
    "multiple": 15,
    "repeated": 15,
    # Medical severity
    "death": 40,
    "fatality": 40,
    "permanent": 30,
    "disability": 25,
    "hospitalization": 20,
    "surgery": 15,
    "emergency": 20,
    # Accident indicators
    "accident": 10,
    "collision": 15,
    "crash": 15,
    "injury": 12,
    "damage": 8,
    # Complexity indicators
    "lawsuit": 25,
    "litigation": 25,
    "attorney": 20,
    "lawyer": 20,
    "dispute": 15,
}


async def triage_claim(request: TriageRequest) -> TriageResponse:
    """
    Perform simple claim risk assessment based on keywords and amount.
    
    Risk score calculation:
    - Keyword matching (0-60 points)
    - Claim amount threshold (0-30 points)
    - Policy type factor (0-10 points)
    
    Args:
        request: Triage request with claim details
        
    Returns:
        Risk assessment with score, level, and flags
    """
    description = request.claim_description.lower()
    amount = request.claim_amount

    # Score from keywords
    keyword_score = 0
    detected_flags = []

    for keyword, score in RISK_KEYWORDS.items():
        if re.search(rf"\b{keyword}\b", description):
            keyword_score += score
            detected_flags.append(keyword)

    # Cap keyword score
    keyword_score = min(keyword_score, 60)

    # Score from claim amount
    # High amounts increase risk (potential fraud or severity)
    amount_score = 0
    if amount > 100_000:
        amount_score = 30
        detected_flags.append("high_value")
    elif amount > 50_000:
        amount_score = 20
        detected_flags.append("elevated_value")
    elif amount > 25_000:
        amount_score = 10

    # Policy type adjustment
    policy_score = 0
    high_risk_policies = ["Auto", "Health"]
    if request.policy_type in high_risk_policies:
        policy_score = 5

    # Calculate total risk score
    total_score = keyword_score + amount_score + policy_score
    total_score = min(total_score, 100)  # Cap at 100

    # Determine risk level
    if total_score >= 60:
        risk_level = "HIGH"
        recommendation = (
            "Immediate manual review required. Escalate to senior adjuster. "
            "Consider fraud investigation if applicable."
        )
    elif total_score >= 30:
        risk_level = "MEDIUM"
        recommendation = (
            "Standard review process. Verify documentation and obtain additional information "
            "before approval."
        )
    else:
        risk_level = "LOW"
        recommendation = (
            "Routine processing. Standard verification procedures apply. "
            "May qualify for fast-track approval."
        )

    logger.info(
        f"Claim triaged: risk_score={total_score}, level={risk_level}, "
        f"amount=${amount:,.2f}, flags={len(detected_flags)}"
    )

    return TriageResponse(
        risk_score=round(total_score, 1),
        risk_level=risk_level,
        flags=detected_flags,
        recommendation=recommendation,
    )


def triage_tool_metadata() -> Dict[str, Any]:
    """Return tool metadata for LangGraph."""
    return {
        "name": "triage_claim",
        "description": (
            "Assess claim risk based on description and amount. "
            "Returns risk score (0-100), level (LOW/MEDIUM/HIGH), and recommendations."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "claim_description": {
                    "type": "string",
                    "description": "Description of the claim",
                },
                "claim_amount": {
                    "type": "number",
                    "description": "Claim amount in dollars",
                },
                "policy_type": {
                    "type": "string",
                    "description": "Type of insurance policy",
                },
            },
            "required": ["claim_description", "claim_amount"],
        },
    }
