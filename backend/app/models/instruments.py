"""RegIntel Finance - Market Lane Instrument Universe Models.

Adheres strictly to Revised M2 Part 1 & Part 4 (DEC-015):
- Models financial instruments across broad market (Large, Mid, Small, Micro).
- Tracks index memberships (Nifty 500, Smallcap 250, Microcap 250).
- Explicitly links market instruments to M1 verified entities by ISIN or CIN.
"""

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class SizeBucket(str, Enum):
    """Broad market size categorization derived from index constituents."""
    LARGE = "LARGE"      # Top 100 (e.g. Nifty 100)
    MID = "MID"          # Next 150 (e.g. Nifty Midcap 150)
    SMALL = "SMALL"      # Smallcap 250
    MICRO = "MICRO"      # Microcap 250
    UNKNOWN = "UNKNOWN"  # Unclassified or unindexed


class Exchange(str, Enum):
    """Primary Indian trading exchanges."""
    NSE = "NSE"
    BSE = "BSE"


class MatchType(str, Enum):
    """Method used to establish M1 entity linkage."""
    ISIN = "ISIN"
    CIN = "CIN"
    MANUAL = "MANUAL"


class Instrument(Base):
    """Core market-lane tradeable equity security."""
    __tablename__ = "instrument"

    instrument_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(10), default=Exchange.NSE.value, nullable=False)
    isin: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    industry: Mapped[str | None] = mapped_column(String(100), nullable=True)
    size_bucket: Mapped[str] = mapped_column(
        String(20), default=SizeBucket.UNKNOWN.value, nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    # Relationships
    aliases: Mapped[list["InstrumentAlias"]] = relationship(
        "InstrumentAlias", back_populates="instrument", cascade="all, delete-orphan"
    )
    index_memberships: Mapped[list["IndexMembership"]] = relationship(
        "IndexMembership", back_populates="instrument", cascade="all, delete-orphan"
    )
    entity_link: Mapped["InstrumentEntityLink | None"] = relationship(
        "InstrumentEntityLink", back_populates="instrument", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_instrument_exchange_symbol", "exchange", "symbol", unique=True),
    )


class InstrumentAlias(Base):
    """Search and ticker aliases for company matching."""
    __tablename__ = "instrument_alias"

    alias_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    instrument_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False, index=True
    )
    alias_text: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_alias: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    instrument: Mapped["Instrument"] = relationship("Instrument", back_populates="aliases")


class IndexMembership(Base):
    """Tracks constituent index memberships and historical inclusion dates."""
    __tablename__ = "index_membership"

    membership_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    instrument_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False, index=True
    )
    index_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    as_of_list_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    instrument: Mapped["Instrument"] = relationship("Instrument", back_populates="index_memberships")

    __table_args__ = (
        Index("ix_index_membership_inst_idx", "instrument_id", "index_name", unique=True),
    )


class InstrumentEntityLink(Base):
    """Direct ground-truth bridge between Market-Lane Instrument and M1 Pipeline Entity."""
    __tablename__ = "instrument_entity_link"

    link_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    instrument_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False, unique=True
    )
    entity_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("entity.entity_id", ondelete="CASCADE"), nullable=False, index=True
    )
    matched_by: Mapped[str] = mapped_column(String(20), default=MatchType.ISIN.value, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    instrument: Mapped["Instrument"] = relationship("Instrument", back_populates="entity_link")

