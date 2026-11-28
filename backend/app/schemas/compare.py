"""Pydantic schemas for Module 2 Stock Comparison and Scorecard.

Adheres strictly to Revised M2 Part 1, Part 3 & Part 4 (Rules 1, 2, 6):
- Strictly NO fields named score, rank, rating, verdict, recommendation, best, or winner.
- Fixed server-side legal disclaimer included on every response.
- Every metric row returns a ValueObject per instrument.
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field

from app.schemas.values import ValueObject
from app.services.market.parameters import MetricCategory, ParameterDirection, ParameterTier


class RowStatus(str, Enum):
    OK = "OK"
    PARTIAL = "PARTIAL"
    UNAVAILABLE = "UNAVAILABLE"


class LeaderStatus(str, Enum):
    LEADER = "LEADER"
    SIMILAR = "SIMILAR"
    TIED = "TIED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class MetricLeaderInfo(BaseModel):
    """Factual, parameter-wise leader notation without recommendation language."""
    status: LeaderStatus = Field(..., description="LEADER | SIMILAR | TIED | NOT_APPLICABLE")
    instrument_id: str | None = Field(default=None, description="ID of instrument with favorable measure")
    label: str | None = Field(default=None, description="'Highest' or 'Lowest' on this specific measure")
    note: str | None = Field(default=None, description="Factual nuance (e.g. 'Higher is generally considered stronger on this measure')")


class ComparisonMetricRow(BaseModel):
    """Single metric scorecard row across all compared instruments."""
    metric_id: str
    category: MetricCategory
    tier: ParameterTier
    plain_label: str
    expert_label: str
    direction: ParameterDirection
    unit: str
    row_status: RowStatus
    explanation: str
    values: dict[str, ValueObject] = Field(
        ..., description="Map of instrument_id to its normalized ValueObject"
    )
    leader: MetricLeaderInfo | None = Field(
        default=None, description="Factual measure leader; null for NEUTRAL metrics or unavailable rows"
    )


class WarningCode(str, Enum):
    DIFFERENT_SECTOR = "DIFFERENT_SECTOR"
    DIFFERENT_SIZE_BUCKET = "DIFFERENT_SIZE_BUCKET"
    MIXED_PERIODS = "MIXED_PERIODS"
    MIXED_BASES = "MIXED_BASES"
    MIXED_PROVENANCE = "MIXED_PROVENANCE"
    STALE_DATA = "STALE_DATA"
    LOW_COVERAGE = "LOW_COVERAGE"
    FINANCIAL_SECTOR_MIX = "FINANCIAL_SECTOR_MIX"


class ComparabilityWarning(BaseModel):
    """Explicit disclosure of accounting or sector variance across compared instruments."""
    code: WarningCode
    message: str
    affected_instrument_ids: list[str] = Field(default_factory=list)


class ComparedInstrumentHeader(BaseModel):
    """Header metadata for an instrument participating in a comparison."""
    instrument_id: str
    symbol: str
    name: str
    sector: str | None
    industry: str | None
    size_bucket: str
    has_filing_evidence: bool = False
    metric_coverage_pct: Decimal = Field(..., description="Percentage of requested metrics with valid data")


class CompareRequest(BaseModel):
    """POST /v1/compare request payload."""
    instrument_ids: list[str] = Field(..., min_length=2, max_length=12, description="2 to 12 instrument IDs to compare")
    tier: ParameterTier = Field(default=ParameterTier.BEGINNER, description="BEGINNER | EXPERT")
    metric_ids: list[str] | None = Field(default=None, description="Optional subset of metric IDs")
    as_of: datetime | None = Field(default=None, description="Optional target evaluation timestamp")


class CompareResponseData(BaseModel):
    """Complete parameter-by-parameter scorecard data."""
    instruments: list[ComparedInstrumentHeader]
    metric_rows: list[ComparisonMetricRow]
    warnings: list[ComparabilityWarning]
    legal_disclaimer: str = Field(
        default="Educational information, not investment advice. Not a SEBI-registered adviser or research analyst. Data may be delayed or incomplete.",
        description="Statutory non-advice disclosure mandated by Part 4 Rule 6",
    )


class RebasedPricePoint(BaseModel):
    trade_date: str
    rebased_prices: dict[str, Decimal | None] = Field(default_factory=dict)  # instrument_id -> price rebased to 100.0
    pct_return: dict[str, Decimal | None] = Field(
        default_factory=dict,
        description="instrument_id -> percentage return from base date starting at 0.0%",
    )
    rebased_ohlc: dict[str, list[Decimal] | None] = Field(
        default_factory=dict,
        description="instrument_id -> [open, close, low, high] rebased to 100.0 for candlestick charting",
    )
    raw_close: dict[str, Decimal | None] = Field(
        default_factory=dict,
        description="instrument_id -> actual un-rebased close price in INR",
    )
    raw_ohlc: dict[str, list[Decimal] | None] = Field(
        default_factory=dict,
        description="instrument_id -> actual un-rebased [open, close, low, high] in INR",
    )


class ComparePricesResponseData(BaseModel):
    instruments: list[ComparedInstrumentHeader]
    base_date: str
    end_date: str | None = Field(default=None, description="Last trading date in the series")
    requested_range: str | None = Field(default=None, description="Range asked for, e.g. 1Y, 3Y")
    requested_start: str | None = Field(default=None, description="Start date implied by the range")
    trading_days: int | None = Field(default=None, description="Number of common trading sessions")
    source: str | None = Field(default=None, description="Price data provider")
    notes: list[str] = Field(default_factory=list, description="Plain-language caveats, e.g. shortened window")
    points: list[RebasedPricePoint]
    adjusted: bool = True
    legal_disclaimer: str = Field(
        default="Educational information, not investment advice. Not a SEBI-registered adviser or research analyst. Data may be delayed or incomplete."
    )


class ShareholdingItem(BaseModel):
    instrument_id: str
    symbol: str
    name: str
    quarter_end: str | None
    promoter_pct: ValueObject
    fii_pct: ValueObject
    dii_pct: ValueObject
    public_pct: ValueObject
    pledged_pct: ValueObject
    num_shareholders: ValueObject


class CompareShareholdingResponseData(BaseModel):
    items: list[ShareholdingItem]
    notice: str | None = None
    legal_disclaimer: str = Field(
        default="Educational information, not investment advice. Not a SEBI-registered adviser or research analyst. Data may be delayed or incomplete."
    )

