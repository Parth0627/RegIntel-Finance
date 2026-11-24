"""Validation engine models: Fact, Evidence, FactEvidence, ValidationResult, and OutboxEvent."""

import enum
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base

# Dialect-portable JSON type
JsonType = JSON().with_variant(JSONB, "postgresql")


class FactStatus(enum.StrEnum):
    CANDIDATE = "CANDIDATE"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    CONFLICT = "CONFLICT"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class OutboxStatus(enum.StrEnum):
    PENDING = "PENDING"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"


class FactEvidence(Base):
    """Junction table connecting validated facts to their supporting evidence spans."""

    __tablename__ = "fact_evidence"

    fact_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("fact.fact_id", ondelete="CASCADE"),
        primary_key=True,
    )
    evidence_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("evidence.evidence_id", ondelete="CASCADE"),
        primary_key=True,
    )


class Evidence(Base):
    """Grounded evidence passage with exact PDF page coordinates and verbatim quote."""

    __tablename__ = "evidence"

    evidence_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("document_version.version_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    bbox: Mapped[dict | None] = mapped_column(JsonType, nullable=True)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    section_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    table_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    cell_ref: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    facts: Mapped[list["Fact"]] = relationship(
        "Fact",
        secondary="fact_evidence",
        back_populates="evidence_items",
    )


class Fact(Base):
    """Validated corporate fact or relation."""

    __tablename__ = "fact"

    fact_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    subject_entity_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("entity.entity_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    relation_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    object_entity_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("entity.entity_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    value_numeric: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    period: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    basis: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[FactStatus] = mapped_column(
        String(30),
        nullable=False,
        default=FactStatus.CANDIDATE,
        index=True,
    )
    extraction_run_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("extraction_run.run_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    candidate_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("candidate_fact.candidate_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("document_version.version_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    fact_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    evidence_items: Mapped[list["Evidence"]] = relationship(
        "Evidence",
        secondary="fact_evidence",
        back_populates="facts",
    )
    validation_results: Mapped[list["ValidationResult"]] = relationship(
        "ValidationResult",
        back_populates="fact",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_fact_lookup", "subject_entity_id", "relation_type", "object_entity_id"),
        Index("ix_fact_key_version", "fact_key", "version_id"),
    )


class ValidationResult(Base):
    """Detailed result of an individual deterministic validation check on a fact."""

    __tablename__ = "validation_result"

    result_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    fact_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("fact.fact_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    check_name: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    detail_json: Mapped[dict | None] = mapped_column(JsonType, nullable=True)
    run_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    fact: Mapped["Fact"] = relationship("Fact", back_populates="validation_results")


class OutboxEvent(Base):
    """Transactional outbox event supporting reliable graph and downstream projection."""

    __tablename__ = "outbox_event"

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JsonType, nullable=False)
    status: Mapped[OutboxStatus] = mapped_column(
        String(20),
        nullable=False,
        default=OutboxStatus.PENDING,
        index=True,
    )
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
