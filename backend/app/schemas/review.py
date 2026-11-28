from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from app.models.review import ReviewAction, ReviewItemType, ReviewStatus


class ReviewItemSummary(BaseModel):
    review_id: str
    item_type: ReviewItemType
    fact_id: str | None = None
    decision_id: str | None = None
    company_id: str | None = None
    version_id: str | None = None
    reason_codes: list[str] = Field(default_factory=list)
    priority: int = 2
    status: ReviewStatus
    version: int
    assigned_to: str | None = None
    created_at: datetime
    resolved_at: datetime | None = None
    # Display fields for the queue table (not stored on the review item)
    company_name: str | None = None
    headline: str | None = None


class ReviewDecisionSummary(BaseModel):
    decision_id: str
    review_id: str
    action: ReviewAction
    editor: str
    note: str | None = None
    decided_at: datetime


class FactReviewDetail(BaseModel):
    fact_id: str
    subject_mention: str | None = None
    subject_entity_id: str | None = None
    subject_entity_name: str | None = None
    relation_type: str
    object_mention: str | None = None
    object_entity_id: str | None = None
    object_entity_name: str | None = None
    value_numeric: Decimal | None = None
    unit: str | None = None
    period: str | None = None
    basis: str | None = None
    status: str
    evidence_id: str | None = None
    evidence_quote: str | None = None
    evidence_page: int | None = None
    evidence_bbox: list[float] | None = None
    version_id: str | None = None


class ValidationResultSummary(BaseModel):
    check_name: str
    passed: bool
    detail_json: dict[str, Any] = Field(default_factory=dict)
    run_at: datetime


class CandidateEntitySuggestion(BaseModel):
    entity_id: str
    canonical_name: str
    cin: str | None = None
    entity_type: str
    score: float | None = None


class ReviewItemDetail(BaseModel):
    item: ReviewItemSummary
    fact: FactReviewDetail | None = None
    validation_results: list[ValidationResultSummary] = Field(default_factory=list)
    candidate_entities: list[CandidateEntitySuggestion] = Field(default_factory=list)
    existing_conflicts: list[FactReviewDetail] = Field(default_factory=list)


class ReviewItemListResponse(BaseModel):
    items: list[ReviewItemSummary]
    total: int
    open_count: int
    resolved_count: int
    progress_percentage: float


class EditedFactFields(BaseModel):
    subject_entity_id: str | None = None
    object_entity_id: str | None = None
    relation_type: str | None = None
    value_numeric: Decimal | None = None
    unit: str | None = None
    period: str | None = None
    basis: str | None = None


class ReviewDecisionRequest(BaseModel):
    action: ReviewAction
    editor: str
    expected_version: int
    note: str | None = None
    edited_fields: EditedFactFields | None = None
    source_entity_id: str | None = None
    target_entity_id: str | None = None
    winner_fact_id: str | None = None


class ReviewDecisionResponse(BaseModel):
    decision_id: str
    review_id: str
    action: ReviewAction
    editor: str
    decided_at: datetime
    item_status: ReviewStatus
    fact_status: str | None = None
    new_version: int
