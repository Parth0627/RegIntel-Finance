"""RegIntel Finance - Market Data Storage Models.

Adheres strictly to Revised M2 Part 1 & Part 4:
- Stores daily price bars with split/bonus adjustment tracking.
- Stores quote, fundamental, and shareholding snapshots with audit provenance.
- Records provider job runs and ingestion health.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PriceBar(Base):
    """Daily OHLCV trading bars with explicit split/bonus adjustment flag."""
    __tablename__ = "price_bar"

    bar_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    instrument_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False, index=True
    )
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    open: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    adjusted: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (
        Index("ix_price_bar_unique_record", "instrument_id", "trade_date", "adjusted", unique=True),
    )


class QuoteSnapshot(Base):
    """Latest trading quote snapshot with TTL freshness."""
    __tablename__ = "quote_snapshot"

    quote_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    instrument_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    ltp: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    change: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0.0"), nullable=False)
    change_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=Decimal("0.0"), nullable=False)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)


class FundamentalSnapshot(Base):
    """Metric-by-metric snapshot of company valuation, solvency, and operational ratios."""
    __tablename__ = "fundamental_snapshot"

    snapshot_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    instrument_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False, index=True
    )
    metric_key: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    value: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    period: Mapped[str | None] = mapped_column(String(30), nullable=True)
    basis: Mapped[str | None] = mapped_column(String(20), nullable=True)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    raw_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_fund_snapshot_inst_metric", "instrument_id", "metric_key", unique=True),
    )


class ShareholdingSnapshot(Base):
    """Quarterly breakdown of equity ownership pattern."""
    __tablename__ = "shareholding_snapshot"

    snapshot_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    instrument_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False, index=True
    )
    quarter_end: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    promoter_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False)
    fii_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False)
    dii_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False)
    public_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False)
    pledged_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), default=Decimal("0.0"), nullable=False)
    num_shareholders: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_shareholding_inst_quarter", "instrument_id", "quarter_end", unique=True),
    )


class ProviderRun(Base):
    """Audit log of market data ingestion and synchronization job runs."""
    __tablename__ = "provider_run"

    run_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    started: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ok: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rows: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

