import enum
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base

# Cross-dialect JSON type
JSONType = JSONB().with_variant(JSON(), "sqlite")


class ReviewItemType(enum.StrEnum):
    FACT = "FACT"
    ENTITY_MATCH = "ENTITY_MATCH"
    CONFLICT = "CONFLICT"


class ReviewStatus(enum.StrEnum):
    OPEN = "OPEN"
    IN_REVIEW = "IN_REVIEW"
    RESOLVED = "RESOLVED"


class ReviewAction(enum.StrEnum):
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    EDIT_AND_ACCEPT = "EDIT_AND_ACCEPT"
    MERGE_ENTITY = "MERGE_ENTITY"
    APPROVE_ALIAS = "APPROVE_ALIAS"
    REJECT_ALIAS = "REJECT_ALIAS"
    PICK_CONFLICT_WINNER = "PICK_CONFLICT_WINNER"
    KEEP_BOTH = "KEEP_BOTH"


def utcnow() -> datetime:
    return datetime.now(UTC)


class ReviewItem(Base):
    """A human-in-the-loop review work item for ambiguous entities, conflicts,

    or failed validation candidates.
    """

    __tablename__ = "review_item"

    review_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    item_type: Mapped[ReviewItemType] = mapped_column(
        Enum(ReviewItemType, name="review_item_type_enum"), nullable=False, index=True
    )
    fact_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("fact.fact_id", ondelete="SET NULL"), nullable=True, index=True
    )
    decision_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("resolution_decision.decision_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    company_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("company.company_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    version_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("document_version.version_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    reason_codes: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    priority: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2, index=True
    )  # 1 = Urgent, 2 = Normal, 3 = Low
    status: Mapped[ReviewStatus] = mapped_column(
        Enum(ReviewStatus, name="review_status_enum"),
        nullable=False,
        default=ReviewStatus.OPEN,
        index=True,
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1
    )  # Optimistic concurrency control lock
    assigned_to: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    fact = relationship("Fact", foreign_keys=[fact_id], lazy="joined")
    decisions = relationship(
        "ReviewDecision",
        back_populates="review_item",
        cascade="all, delete-orphan",
        order_by="ReviewDecision.decided_at.desc()",
    )


class ReviewDecision(Base):
    """Immutable audit trail record of a human reviewer's decision."""

    __tablename__ = "review_decision"

    decision_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    review_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("review_item.review_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action: Mapped[ReviewAction] = mapped_column(
        Enum(ReviewAction, name="review_action_enum"), nullable=False, index=True
    )
    editor: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    before_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    after_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    # Relationship
    review_item = relationship("ReviewItem", back_populates="decisions")
