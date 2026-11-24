from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class RawCandidateFact(BaseModel):
    """Raw candidate proposed by the LLM."""

    subject: str = Field(..., description="Subject corporate entity or individual mention")
    relation_type: str = Field(
        ...,
        description="Closed relation: OWNS, PROMOTER_OF, SUBSIDIARY_OF, SUPPLIES_TO, AUDITS, etc.",
    )
    object: str = Field(..., description="Object entity or counterparty mention")
    value: str | float | int | None = Field(None, description="Numerical metric value if stated")
    unit: str | None = Field(None, description="Unit of measurement (%, INR crore, etc.)")
    period: str | None = Field(None, description="Fiscal period or date if stated")
    basis: str | None = Field(
        None, description="Accounting basis if stated (Standalone, Consolidated)"
    )
    evidence_quote: str = Field(
        ..., description="Exact verbatim contiguous quote copied from chunk text"
    )


class LLMExtractionPayload(BaseModel):
    """Structured JSON schema returned by Gemini."""

    candidates: list[RawCandidateFact] = Field(default_factory=list)


class ExtractRequest(BaseModel):
    """API request payload to start candidate extraction."""

    model_id: str = "gemini-1.5-flash"
    prompt_version: str = "v1"
    section_filter: list[str] | None = None
    dry_run: bool = False
    max_chunks: int | None = None
    batch_size: int = 10
    concurrency_limit: int = 3


class CandidateFactItem(BaseModel):
    candidate_id: str
    run_id: str
    subject_mention: str
    subject_entity_id: str | None = None
    relation_type: str | None = None
    object_mention: str
    object_entity_id: str | None = None
    value_numeric: Decimal | None = None
    unit: str | None = None
    period: str | None = None
    basis: str | None = None
    evidence_chunk_id: str
    evidence_page: int
    evidence_quote: str
    evidence_bbox: dict[str, Any] | None = None
    confidence: float
    status: str
    created_at: datetime


class RejectedCandidateItem(BaseModel):
    rejection_id: str
    run_id: str
    evidence_chunk_id: str | None = None
    reason: str
    raw_candidate_json: dict[str, Any]
    created_at: datetime


class ExtractionRunResponse(BaseModel):
    run_id: str
    version_id: str
    model_id: str
    prompt_version: str
    schema_version: str
    status: str
    started_at: datetime
    finished_at: datetime | None = None
    cost_tokens: int
    chunks_processed: int
    candidates_count: int
    rejected_count: int
    candidates: list[CandidateFactItem] = Field(default_factory=list)
    rejected: list[RejectedCandidateItem] = Field(default_factory=list)


class DryRunResponse(BaseModel):
    dry_run: bool = True
    version_id: str
    total_chunks: int
    selected_chunks_count: int
    estimated_input_tokens: int
    estimated_cost_usd: float
    selected_sections: list[str]
    sample_chunks: list[dict[str, Any]]


class ExtractJobResponse(BaseModel):
    job_id: str
    version_id: str
    status: str
    message: str
