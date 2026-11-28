import enum
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    DateTime,
    Enum,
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


class CandidateStatus(enum.StrEnum):
    CANDIDATE = "CANDIDATE"
    REJECTED = "REJECTED"


class ExtractionRunStatus(enum.StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ClosedRelationType(enum.StrEnum):
    OWNS = "OWNS"
    PROMOTER_OF = "PROMOTER_OF"
    SUBSIDIARY_OF = "SUBSIDIARY_OF"
    SUPPLIES_TO = "SUPPLIES_TO"
    AUDITS = "AUDITS"
    LENDS_TO = "LENDS_TO"
    CEO_OF = "CEO_OF"
    CFO_OF = "CFO_OF"
    COMPANY_SECRETARY_OF = "COMPANY_SECRETARY_OF"


class ExtractionRun(Base):
    """Execution run for proposing candidate facts from filing chunks."""

    __tablename__ = "extraction_run"

    run_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("document_version.version_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_id: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1")
    status: Mapped[ExtractionRunStatus] = mapped_column(
        Enum(ExtractionRunStatus, name="extraction_run_status"),
        nullable=False,
        default=ExtractionRunStatus.PENDING,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    config_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    cost_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunks_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    candidates_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Relationships
    candidates: Mapped[list["CandidateFact"]] = relationship(
        "CandidateFact", back_populates="run", cascade="all, delete-orphan"
    )
    rejected_candidates: Mapped[list["RejectedCandidate"]] = relationship(
        "RejectedCandidate", back_populates="run", cascade="all, delete-orphan"
    )


class CandidateFact(Base):
    """Proposed corporate fact or relation extracted from a cited chunk span."""

    __tablename__ = "candidate_fact"

    candidate_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    run_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("extraction_run.run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_mention: Mapped[str] = mapped_column(String(256), nullable=False)
    subject_entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    relation_type: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    object_mention: Mapped[str] = mapped_column(String(256), nullable=False)
    object_entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    value_numeric: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    period: Mapped[str | None] = mapped_column(String(64), nullable=True)
    basis: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Citation & Evidence provenance
    evidence_chunk_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("chunk.chunk_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    evidence_page: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence_quote: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_bbox: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)

    confidence: Mapped[float] = mapped_column(Numeric(4, 3), nullable=False, default=0.850)
    status: Mapped[CandidateStatus] = mapped_column(
        Enum(CandidateStatus, name="candidate_status"),
        nullable=False,
        default=CandidateStatus.CANDIDATE,
    )
    raw_llm_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    # Relationships
    run: Mapped["ExtractionRun"] = relationship("ExtractionRun", back_populates="candidates")

    __table_args__ = (
        Index("ix_candidate_fact_run_chunk", "run_id", "evidence_chunk_id"),
        Index("ix_candidate_fact_status", "status"),
    )


class RejectedCandidate(Base):
    """Candidate that failed post-LLM deterministic guards."""

    __tablename__ = "rejected_candidate"

    rejection_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    run_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("extraction_run.run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    evidence_chunk_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    reason: Mapped[str] = mapped_column(String(128), nullable=False)
    raw_candidate_json: Mapped[dict[str, Any]] = mapped_column(
        JsonType, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    # Relationships
    run: Mapped["ExtractionRun"] = relationship(
        "ExtractionRun", back_populates="rejected_candidates"
    )


class LLMCache(Base):
    """Deterministic cache for LLM extraction responses
    keyed by (chunk_hash, prompt_version, model_id).
    """

    __tablename__ = "llm_cache"

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    chunk_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    model_id: Mapped[str] = mapped_column(String(64), nullable=False)
    response_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
