"""Premium calculation tool."""

import logging
from typing import Dict, Any

from app.models.schemas import PremiumRequest, PremiumResponse

logger = logging.getLogger(__name__)


# Base premium rates (monthly) per $100k coverage
BASE_RATES = {
    "Life": {"base": 50.0, "smoker_multiplier": 2.5, "age_factor": 0.02},
    "Auto": {"base": 120.0, "smoker_multiplier": 1.0, "age_factor": -0.01},  # Younger = higher
    "Home": {"base": 80.0, "smoker_multiplier": 1.0, "age_factor": 0.01},
    "Health": {"base": 350.0, "smoker_multiplier": 2.0, "age_factor": 0.03},
}


async def calculate_premium(request: PremiumRequest) -> PremiumResponse:
    """
    Calculate premium adjustment based on risk factors.
    
    Simplified calculation for demonstration:
    - Base rate per $100k coverage
    - Age factor (older = higher for life/health)
    - Smoker multiplier
    
    Args:
        request: Premium calculation request
        
    Returns:
        Premium calculation result with delta
    """
    policy_type = request.policy_type
    rates = BASE_RATES.get(policy_type, BASE_RATES["Life"])

    # Calculate base premium (per month)
    coverage_units = request.coverage_amount / 100_000
    base_monthly = rates["base"] * coverage_units

    # Age adjustment
    age_delta = (request.age - 40) * rates["age_factor"]  # 40 is reference age
    age_adjusted = base_monthly * (1 + age_delta)

    # Smoker adjustment
    if request.is_smoker:
        adjusted_premium = age_adjusted * rates["smoker_multiplier"]
    else:
        adjusted_premium = age_adjusted

    # Calculate delta
    premium_delta = adjusted_premium - base_monthly
    delta_percentage = (premium_delta / base_monthly) * 100 if base_monthly > 0 else 0

    # Generate explanation
    factors = []
    if abs(age_delta) > 0.1:
        direction = "increases" if age_delta > 0 else "decreases"
        factors.append(f"age {request.age} {direction} premium")
    if request.is_smoker:
        factors.append(f"smoker status adds {rates['smoker_multiplier']}x multiplier")

    reason = (
        f"Premium adjusted based on: {', '.join(factors)}"
        if factors
        else "Standard premium applies"
    )

    logger.info(
        f"Premium calculated: ${adjusted_premium:.2f}/mo "
        f"(delta: ${premium_delta:+.2f}, {delta_percentage:+.1f}%)"
    )

    return PremiumResponse(
        original_premium=round(base_monthly, 2),
        adjusted_premium=round(adjusted_premium, 2),
        premium_delta=round(premium_delta, 2),
        delta_percentage=round(delta_percentage, 1),
        reason=reason,
    )


def premium_tool_metadata() -> Dict[str, Any]:
    """Return tool metadata for LangGraph."""
    return {
        "name": "calculate_premium",
        "description": (
            "Calculate insurance premium adjustment based on age, smoker status, "
            "and coverage amount. Returns premium delta and explanation."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "age": {"type": "integer", "description": "Applicant age"},
                "is_smoker": {"type": "boolean", "description": "Whether applicant is a smoker"},
                "coverage_amount": {
                    "type": "number",
                    "description": "Coverage amount in dollars",
                },
                "policy_type": {
                    "type": "string",
                    "enum": ["Life", "Auto", "Home", "Health"],
                    "description": "Type of insurance policy",
                },
            },
            "required": ["age", "coverage_amount"],
        },
    }
