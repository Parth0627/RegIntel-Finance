from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.entities import (
    AliasStatus,
    EntityStatus,
    EntityType,
    ResolutionMethod,
    ResolutionStatus,
)


class ResolveMentionRequest(BaseModel):
    """Batch request to resolve raw corporate/person mentions."""

    mentions: list[str] = Field(..., min_length=1, max_length=500)
    context: dict[str, Any] | None = Field(
        default=None, description="Optional filing or chunk context"
    )


class ResolutionDecisionItem(BaseModel):
    """Output for a single mention resolution decision."""

    decision_id: str
    mention_text: str
    candidate_entity_id: str | None = None
    canonical_name: str | None = None
    entity_type: EntityType | None = None
    method: ResolutionMethod
    score: float | None = None
    status: ResolutionStatus
    decided_by: str
    decided_at: datetime
    details: dict[str, Any] | None = None


class BatchResolutionResponse(BaseModel):
    """List of resolved or flagged decisions."""

    decisions: list[ResolutionDecisionItem]
    total_count: int
    auto_resolved_count: int
    needs_review_count: int


class EntityAliasItem(BaseModel):
    """An approved, pending, or rejected entity alias."""

    alias_id: str
    entity_id: str
    alias_text: str
    normalized_alias: str
    status: AliasStatus
    source_evidence_id: str | None = None
    created_at: datetime


class EntityResponse(BaseModel):
    """Canonical entity representation with associated aliases."""

    entity_id: str
    entity_type: EntityType
    canonical_name: str
    cin: str | None = None
    isin: str | None = None
    status: EntityStatus
    aliases: list[EntityAliasItem] = []
    created_at: datetime


class MergeEntityRequest(BaseModel):
    """Request to merge a duplicate entity into a canonical target entity."""

    source_entity_id: str
    target_entity_id: str
    decided_by: str = "human:reviewer"


class MergeEntityResponse(BaseModel):
    """Result of an entity merge operation."""

    merge_id: str
    source_entity_id: str
    target_entity_id: str
    moved_aliases_count: int
    decided_at: datetime
