import enum
from datetime import UTC, datetime
from typing import Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base


class ChunkType(enum.StrEnum):
    TEXT = "text"
    TABLE = "table"
    TABLE_ROW_GROUP = "table_row_group"


class Chunk(Base):
    """Structure-aware chunk preserving section context, bounding provenance, and embeddings."""

    __tablename__ = "chunk"

    chunk_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("document_version.version_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("company.company_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_start: Mapped[int] = mapped_column(Integer, nullable=False)
    page_end: Mapped[int] = mapped_column(Integer, nullable=False)
    section_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    chunk_type: Mapped[ChunkType] = mapped_column(
        Enum(ChunkType, name="chunk_type_enum"),
        nullable=False,
        default=ChunkType.TEXT,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False)
    source_block_ids: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
        default=list,
    )
    source_table_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("table.table_id", ondelete="SET NULL"),
        nullable=True,
    )
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(384).with_variant(JSON, "sqlite"),
        nullable=True,
    )
    tsv = mapped_column(
        TSVECTOR().with_variant(Text, "sqlite"),
        nullable=True,
    )
    index_version: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    document_version: Mapped["DocumentVersion"] = relationship("DocumentVersion")  # noqa: F821
    company: Mapped["Company"] = relationship("Company")  # noqa: F821
    source_table: Mapped[Optional["Table"]] = relationship("Table")  # noqa: F821

    __table_args__ = (
        Index("idx_chunk_version_section", "version_id", "section_path"),
        Index("idx_chunk_company", "company_id"),
        Index("idx_chunk_pages", "version_id", "page_start", "page_end"),
    )
