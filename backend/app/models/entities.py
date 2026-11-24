import enum
from datetime import UTC, datetime
from typing import Optional

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base

# Dialect-portable JSON type
JsonType = JSON().with_variant(JSONB, "postgresql")


class EntityType(enum.StrEnum):
    COMPANY = "COMPANY"
    PERSON = "PERSON"
    ORG = "ORG"
    PROMOTER_GROUP = "PROMOTER_GROUP"
    OTHER = "OTHER"


class EntityStatus(enum.StrEnum):
    APPROVED = "APPROVED"
    PENDING = "PENDING"
    REJECTED = "REJECTED"


class AliasStatus(enum.StrEnum):
    APPROVED = "APPROVED"
    PENDING = "PENDING"
    REJECTED = "REJECTED"


class ResolutionMethod(enum.StrEnum):
    EXACT_ID = "EXACT_ID"
    APPROVED_ALIAS = "APPROVED_ALIAS"
    FUZZY_SUGGESTION = "FUZZY_SUGGESTION"
    NEW_ENTITY = "NEW_ENTITY"
    HUMAN = "HUMAN"


class ResolutionStatus(enum.StrEnum):
    AUTO_RESOLVED = "AUTO_RESOLVED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    RESOLVED_BY_HUMAN = "RESOLVED_BY_HUMAN"


class Entity(Base):
    """Canonical corporate, person, promoter group, or organization entity."""

    __tablename__ = "entity"

    entity_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    entity_type: Mapped[EntityType] = mapped_column(
        String(50),
        nullable=False,
        default=EntityType.COMPANY,
        index=True,
    )
    canonical_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    cin: Mapped[str | None] = mapped_column(String(21), nullable=True, unique=True, index=True)
    isin: Mapped[str | None] = mapped_column(String(12), nullable=True, index=True)
    status: Mapped[EntityStatus] = mapped_column(
        String(20),
        nullable=False,
        default=EntityStatus.APPROVED,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    aliases: Mapped[list["EntityAlias"]] = relationship(
        "EntityAlias",
        back_populates="entity",
        cascade="all, delete-orphan",
    )
    decisions: Mapped[list["ResolutionDecision"]] = relationship(
        "ResolutionDecision",
        back_populates="candidate_entity",
    )

    __table_args__ = (Index("ix_entity_canonical_lower", "canonical_name"),)


class EntityAlias(Base):
    """Known alias or surface variation mapped to a canonical entity."""

    __tablename__ = "entity_alias"

    alias_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    entity_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("entity.entity_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alias_text: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_alias: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    status: Mapped[AliasStatus] = mapped_column(
        String(20),
        nullable=False,
        default=AliasStatus.APPROVED,
        index=True,
    )
    source_evidence_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    entity: Mapped["Entity"] = relationship("Entity", back_populates="aliases")

    __table_args__ = (Index("ix_entity_alias_norm_status", "normalized_alias", "status"),)


class ResolutionDecision(Base):
    """Audit record of how a raw mention was resolved or flagged for review."""

    __tablename__ = "resolution_decision"

    decision_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    mention_text: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    candidate_entity_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("entity.entity_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    method: Mapped[ResolutionMethod] = mapped_column(
        String(50),
        nullable=False,
        default=ResolutionMethod.FUZZY_SUGGESTION,
    )
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[ResolutionStatus] = mapped_column(
        String(30),
        nullable=False,
        default=ResolutionStatus.NEEDS_REVIEW,
        index=True,
    )
    decided_by: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="system:entity_resolver",
    )
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    details: Mapped[dict | None] = mapped_column(JsonType, nullable=True)

    candidate_entity: Mapped[Optional["Entity"]] = relationship(
        "Entity", back_populates="decisions"
    )


class EntityMergeAudit(Base):
    """Audit trail for merged entities supporting verification and reversibility."""

    __tablename__ = "entity_merge_audit"

    merge_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source_entity_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    target_entity_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("entity.entity_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_canonical_name: Mapped[str] = mapped_column(String(255), nullable=False)
    moved_alias_ids: Mapped[list] = mapped_column(JsonType, nullable=False)
    decided_by: Mapped[str] = mapped_column(String(100), nullable=False)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
