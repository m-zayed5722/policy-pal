"""Authentication middleware for APIM subscription key validation."""

import logging
from typing import Optional

from fastapi import HTTPException, Header, status

from app.deps import get_settings

logger = logging.getLogger(__name__)


async def validate_apim_key(
    ocp_apim_subscription_key: Optional[str] = Header(None, alias="Ocp-Apim-Subscription-Key"),
) -> str:
    """
    Validate APIM subscription key from header.
    
    In production, this would be handled by Azure APIM itself.
    This is a stub for local development and testing.
    
    Args:
        ocp_apim_subscription_key: APIM subscription key from header
        
    Returns:
        The validated key
        
    Raises:
        HTTPException: If auth is required and key is invalid
    """
    settings = get_settings()

    # If auth not required (dev mode), pass through
    if not settings.auth_required:
        logger.debug("Auth bypassed (AUTH_REQUIRED=false)")
        return "dev-bypass"

    # Check if key is provided
    if not ocp_apim_subscription_key:
        logger.warning("Missing Ocp-Apim-Subscription-Key header")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Ocp-Apim-Subscription-Key header",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    # In dev/test, validate against configured keys
    # In production, APIM handles this validation
    if settings.apim_valid_keys:
        valid_keys = [k.strip() for k in settings.apim_valid_keys.split(",")]
        if ocp_apim_subscription_key not in valid_keys:
            logger.warning(f"Invalid subscription key: {ocp_apim_subscription_key[:8]}...")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid subscription key",
            )

    logger.debug("APIM key validated successfully")
    return ocp_apim_subscription_key


def get_tenant_from_key(subscription_key: str) -> str:
    """
    Extract tenant from subscription key (stub).
    
    In production, this could map APIM subscription to tenant via database.
    For now, return default tenant.
    """
    settings = get_settings()
    # TODO: Implement tenant mapping logic
    return settings.default_tenant
