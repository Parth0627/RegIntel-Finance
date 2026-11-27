import enum
from datetime import UTC, datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class FilingType(enum.StrEnum):
    DRHP = "DRHP"
    RHP = "RHP"
    PROSPECTUS = "PROSPECTUS"
    ANNUAL_REPORT = "ANNUAL_REPORT"
    ADDENDUM = "ADDENDUM"
    CORRIGENDUM = "CORRIGENDUM"


class DocumentVersionStatus(enum.StrEnum):
    REGISTERED = "REGISTERED"
    PARSING = "PARSING"
    PARSED = "PARSED"
    FAILED = "FAILED"


class IngestionRequestStatus(enum.StrEnum):
    PENDING = "PENDING"
    FULFILLED = "FULFILLED"
    REJECTED = "REJECTED"


class CoverageState(enum.StrEnum):
    VERIFIED = "VERIFIED"
    AUTO_EXTRACTED = "AUTO_EXTRACTED"
    INGESTING = "INGESTING"
    NOT_INGESTED = "NOT_INGESTED"


class Company(Base):
    """Company registered in the RegIntel repository."""

    __tablename__ = "company"

    company_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    canonical_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    cin: Mapped[str | None] = mapped_column(String(21), nullable=True, unique=True, index=True)
    isin: Mapped[str | None] = mapped_column(String(12), nullable=True, index=True)
    sector: Mapped[str] = mapped_column(String(100), nullable=False, default="Renewable Energy")
    sector_group: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    # False hides the company from the registry (search, badges, Compare) without deleting it,
    # e.g. when no valid filing is on file. Set back to True to restore it.
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    inactive_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    documents: Mapped[list["Document"]] = relationship("Document", back_populates="company")
    ingestion_requests: Mapped[list["IngestionRequest"]] = relationship(
        "IngestionRequest", back_populates="company", cascade="all, delete-orphan"
    )


class Document(Base):
    """Logical regulatory filing document."""

    __tablename__ = "document"

    document_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("company.company_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    filing_type: Mapped[FilingType] = mapped_column(
        Enum(FilingType, name="filing_type_enum"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    filing_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    company: Mapped["Company"] = relationship("Company", back_populates="documents")
    versions: Mapped[list["DocumentVersion"]] = relationship(
        "DocumentVersion", back_populates="document"
    )


class DocumentVersion(Base):
    """Immutable version of a regulatory filing PDF bytes."""

    __tablename__ = "document_version"

    version_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("document.document_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_label: Mapped[str] = mapped_column(String(100), nullable=False, default="v1")
    supersedes_version_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("document_version.version_id", ondelete="SET NULL"),
        nullable=True,
    )
    storage_ref: Mapped[str] = mapped_column(String(512), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[DocumentVersionStatus] = mapped_column(
        Enum(DocumentVersionStatus, name="document_version_status_enum"),
        nullable=False,
        default=DocumentVersionStatus.REGISTERED,
    )
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    document: Mapped["Document"] = relationship("Document", back_populates="versions")
    supersedes: Mapped[Optional["DocumentVersion"]] = relationship(
        "DocumentVersion", remote_side=[version_id], foreign_keys=[supersedes_version_id]
    )

    __table_args__ = (
        UniqueConstraint("document_id", "sha256", name="uq_document_sha256"),
        Index("idx_docversion_supersedes", "supersedes_version_id"),
    )


class IngestionRequest(Base):
    """User-submitted request to ingest regulatory filings for an uningested company."""

    __tablename__ = "ingestion_request"

    request_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("company.company_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    canonical_name: Mapped[str] = mapped_column(String(255), nullable=False)
    cin: Mapped[str | None] = mapped_column(String(21), nullable=True)
    requested_by: Mapped[str] = mapped_column(String(100), nullable=False, default="user")
    requested_by_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[IngestionRequestStatus] = mapped_column(
        Enum(IngestionRequestStatus, name="ingestion_request_status_enum"),
        nullable=False,
        default=IngestionRequestStatus.PENDING,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    company: Mapped["Company"] = relationship("Company", back_populates="ingestion_requests")
