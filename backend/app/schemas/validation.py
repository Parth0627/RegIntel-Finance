from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.validation import FactStatus


class ValidationResultItem(BaseModel):
    """Detailed result of a single deterministic check."""

    result_id: str
    check_name: str
    passed: bool
    detail_json: dict[str, Any] | None = None
    run_at: datetime


class FactValidationResponse(BaseModel):
    """Explainability report for a validated fact."""

    fact_id: str
    status: FactStatus
    fact_key: str
    relation_type: str
    subject_entity_id: str | None = None
    object_entity_id: str | None = None
    value_numeric: str | None = None
    unit: str | None = None
    period: str | None = None
    basis: str | None = None
    evidence_count: int
    validation_results: list[ValidationResultItem] = []


class ValidateFilingResponse(BaseModel):
    """Outcome of validating all candidate facts for a filing version."""

    version_id: str
    total_candidates: int
    accepted_count: int
    rejected_count: int
    conflict_count: int
    needs_review_count: int
