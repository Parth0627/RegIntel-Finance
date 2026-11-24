import enum
from typing import Optional

from sqlalchemy import (
    Boolean,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base


class BlockType(enum.StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    TABLE_CAPTION = "table_caption"
    FOOTNOTE = "footnote"
    OTHER = "other"


class Page(Base):
    """A single page of an ingested regulatory filing PDF."""

    __tablename__ = "page"

    page_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("document_version.version_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # 1-based page number (aligns with PDF.js)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[float] = mapped_column(Float, nullable=False)
    height: Mapped[float] = mapped_column(Float, nullable=False)
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    text_quality_flag: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Relationships
    document_version: Mapped["DocumentVersion"] = relationship("DocumentVersion")  # noqa: F821
    blocks: Mapped[list["Block"]] = relationship(
        "Block",
        back_populates="page",
        cascade="all, delete-orphan",
        order_by="Block.reading_order",
    )
    tables: Mapped[list["Table"]] = relationship(
        "Table",
        back_populates="page",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("version_id", "page_number", name="uq_page_version_number"),
        Index("idx_page_version_number", "version_id", "page_number"),
    )


class Block(Base):
    """A structural text block (heading, paragraph, list item, etc.) with coordinates."""

    __tablename__ = "block"

    block_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    page_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("page.page_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    block_type: Mapped[BlockType] = mapped_column(
        Enum(BlockType, name="block_type_enum"),
        nullable=False,
        default=BlockType.PARAGRAPH,
    )
    reading_order: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    bbox: Mapped[list[float]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )  # [x0, y0, x1, y1]
    section_path: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Relationships
    page: Mapped["Page"] = relationship("Page", back_populates="blocks")

    __table_args__ = (Index("idx_block_page_reading", "page_id", "reading_order"),)


class Table(Base):
    """A structured table extracted from a page, with split tracking for large tables."""

    __tablename__ = "table"

    table_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("document_version.version_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("page.page_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    bbox: Mapped[list[float]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )  # [x0, y0, x1, y1]
    header_rows: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    section_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    part_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    parent_table_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("table.table_id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    page: Mapped["Page"] = relationship("Page", back_populates="tables")
    cells: Mapped[list["TableCell"]] = relationship(
        "TableCell",
        back_populates="table",
        cascade="all, delete-orphan",
        order_by="TableCell.row_idx, TableCell.col_idx",
    )
    parent_table: Mapped[Optional["Table"]] = relationship(
        "Table",
        remote_side=[table_id],
        backref="parts",
    )

    __table_args__ = (
        Index("idx_table_version", "version_id"),
        Index("idx_table_page", "page_id"),
    )


class TableCell(Base):
    """An individual cell within a structured table."""

    __tablename__ = "table_cell"

    cell_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    table_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("table.table_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    col_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    rowspan: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    colspan: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_header: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bbox: Mapped[list[float] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )  # [x0, y0, x1, y1]

    # Relationships
    table: Mapped["Table"] = relationship("Table", back_populates="cells")

    __table_args__ = (Index("idx_cell_table_coords", "table_id", "row_idx", "col_idx"),)
