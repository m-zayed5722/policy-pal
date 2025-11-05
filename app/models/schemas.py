"""Pydantic models and schemas for PolicyPal."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# ============================================================================
# API Request/Response Models
# ============================================================================


class ChatRequest(BaseModel):
    """Request model for /chat endpoint."""

    prompt: str = Field(..., description="User's question or request")
    tenant_id: Optional[str] = Field(None, description="Tenant identifier for multi-tenancy")
    filters: Optional[dict[str, str]] = Field(
        None,
        description="Optional filters: policy_type, jurisdiction",
        examples=[{"policy_type": "Life", "jurisdiction": "CA"}],
    )


class ChatDelta(BaseModel):
    """Streaming delta response."""

    delta: str = Field(..., description="Incremental text chunk")


class ChatResponse(BaseModel):
    """Final chat response (non-streaming)."""

    response: str
    intent: Optional[str] = None
    sources: Optional[list[str]] = None


class IngestRequest(BaseModel):
    """Request model for /ingest endpoint."""

    file_path: str = Field(..., description="Path to file to ingest")
    tenant_id: str = Field(default="manu-demo", description="Tenant identifier")
    policy_type: Optional[str] = Field(None, description="Policy type (Life, Auto, etc.)")
    jurisdiction: Optional[str] = Field(None, description="Jurisdiction code (CA, US, etc.)")
    doc_id: Optional[str] = Field(None, description="Document identifier")


class IngestResponse(BaseModel):
    """Response for ingestion endpoint."""

    status: str
    chunks_created: int
    doc_id: str
    message: str


# ============================================================================
# Cosmos DB Document Models
# ============================================================================


class ChunkDocument(BaseModel):
    """Schema for chunks collection in Cosmos DB."""

    id: Optional[str] = Field(None, alias="_id", description="Chunk ID")
    tenant_id: str = Field(..., description="Tenant identifier")
    doc_id: str = Field(..., description="Source document identifier")
    section: Optional[str] = Field(None, description="Document section or hierarchy")
    text: str = Field(..., description="Chunk text content")
    embedding: list[float] = Field(..., description="Vector embedding")
    policy_type: Optional[str] = Field(None, description="Policy type classification")
    jurisdiction: Optional[str] = Field(None, description="Legal jurisdiction")
    effective_date: Optional[str] = Field(None, description="Policy effective date (ISO)")
    hash: str = Field(..., description="SHA256 hash of text for deduplication")
    created_utc: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat() + "Z",
        description="Creation timestamp",
    )

    class Config:
        populate_by_name = True


# ============================================================================
# LangGraph State Models
# ============================================================================


class GraphContext(BaseModel):
    """State passed through LangGraph nodes."""

    messages: list[dict[str, Any]] = Field(default_factory=list, description="Chat history")
    intent: Optional[str] = Field(None, description="Detected user intent")
    retrieved: list[dict[str, Any]] = Field(
        default_factory=list, description="Retrieved RAG chunks"
    )
    tool_results: dict[str, Any] = Field(default_factory=dict, description="Tool outputs")
    tenant_id: str = Field(default="manu-demo", description="Tenant context")
    filters: dict[str, str] = Field(default_factory=dict, description="Metadata filters")
    final_response: str = Field(default="", description="Final LLM response")

    class Config:
        arbitrary_types_allowed = True


# ============================================================================
# Tool Models
# ============================================================================


class PremiumRequest(BaseModel):
    """Input for premium calculation tool."""

    age: int = Field(..., ge=0, le=120)
    is_smoker: bool = Field(default=False)
    coverage_amount: float = Field(..., gt=0)
    policy_type: str = Field(default="Life")


class PremiumResponse(BaseModel):
    """Output from premium calculation."""

    original_premium: float
    adjusted_premium: float
    premium_delta: float
    delta_percentage: float
    reason: str


class TriageRequest(BaseModel):
    """Input for claim triage tool."""

    claim_description: str
    claim_amount: float = Field(..., gt=0)
    policy_type: str = Field(default="Life")


class TriageResponse(BaseModel):
    """Output from claim triage."""

    risk_score: float = Field(..., ge=0, le=100, description="0=low risk, 100=high risk")
    risk_level: str = Field(..., description="LOW, MEDIUM, HIGH")
    flags: list[str] = Field(default_factory=list, description="Detected risk flags")
    recommendation: str
