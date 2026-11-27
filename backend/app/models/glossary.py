"""RegIntel Finance - Module 3 Glossary Storage Models.

Defines the database schema for the curated financial and regulatory glossary.
Adheres strictly to M3 Specification:
- Canonical term and indexed aliases for O(1) resolution
- Categorization across profitability, ownership, balance-sheet, IPO, risk, regulatory
- Difficulty grading: beginner, intermediate, advanced
- Status flag: DRAFT, APPROVED (only APPROVED terms served to learners)
- Traceable source references to SEBI regulations, Companies Act, or filing evidence IDs
"""

import enum
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    DateTime,
    Enum as SAEnum,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.db.base import Base

# Cross-dialect JSON type
JSONType = JSONB().with_variant(JSON(), "sqlite")


class GlossaryCategory(str, enum.Enum):
    PROFITABILITY = "profitability"
    OWNERSHIP = "ownership"
    BALANCE_SHEET = "balance-sheet"
    IPO = "IPO"
    RISK = "risk"
    REGULATORY = "regulatory"
    TECHNICAL = "technical"  # chart patterns and price indicators


class GlossaryDifficulty(str, enum.Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class GlossaryStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"


class GlossaryTerm(Base):
    """Authoritative glossary term record serving as the M3 trust anchor."""

    __tablename__ = "glossary_term"

    term_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    canonical_term: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    aliases: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    category: Mapped[GlossaryCategory] = mapped_column(
        SAEnum(GlossaryCategory, name="glossary_category_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    difficulty: Mapped[GlossaryDifficulty] = mapped_column(
        SAEnum(GlossaryDifficulty, name="glossary_difficulty_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    definition_text: Mapped[str] = mapped_column(Text, nullable=False)
    plain_meaning: Mapped[str | None] = mapped_column(Text, nullable=True)
    why_it_matters: Mapped[str | None] = mapped_column(Text, nullable=True)
    how_to_read: Mapped[str | None] = mapped_column(Text, nullable=True)
    simple_analogy: Mapped[str | None] = mapped_column(Text, nullable=True)
    common_misconceptions: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    related_term_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    history_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    example_metric_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    formula_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    metric_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[GlossaryStatus] = mapped_column(
        SAEnum(GlossaryStatus, name="glossary_status_enum", native_enum=False),
        nullable=False,
        default=GlossaryStatus.DRAFT,
        index=True,
    )
    source_refs: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    reviewed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    example_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    audit_log: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_glossary_term_category_status", "category", "status"),
        Index("ix_glossary_term_difficulty_status", "difficulty", "status"),
    )
