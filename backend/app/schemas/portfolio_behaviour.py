"""Pydantic schemas for Module 4.4a: Portfolio Behaviour Analytics and Session Fact Pack.

Adheres to:
- Part A4: Deterministic Math, Decimal types.
- Rule 1 & 2: ValueObject encapsulation with ProvenanceClass.DERIVED and QualityFlag annotations.
- Minimum data rules: typed reasons when data is insufficient (never 0 or invented).
- Privacy: hashed user identifier, zero personal information.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any
from pydantic import BaseModel, Field

from app.schemas.portfolio import HoldingResponse, OrderFillResponse, PortfolioAnalyticsResponse
from app.schemas.values import ProvenanceClass, QualityFlag, ValueObject


class ConcentrationMetrics(BaseModel):
    """Measures portfolio asset distribution and exposure concentration."""

    max_single_position_weight: ValueObject = Field(description="Maximum weight observed in any single equity position")
    top_1_weight: ValueObject = Field(description="Weight of largest holding at evaluation end date")
    top_3_weight: ValueObject = Field(description="Aggregate weight of top 3 holdings at evaluation end date")
    herfindahl_index: ValueObject = Field(description="Herfindahl-Hirschman Index (sum of squared fractional weights)")
    days_above_50pct_single_stock: ValueObject = Field(description="Count of days where any single equity exceeded 50% of equity")
    cash_drag_pct: ValueObject = Field(description="Average cash allocation weight over the evaluation period")
    daily_holding_weights: list[dict[str, Any]] = Field(default_factory=list, description="Daily asset weights breakdown")


class TradingActivityMetrics(BaseModel):
    """Measures trading velocity, transaction turnover, and friction costs."""

    trade_count: ValueObject = Field(description="Total number of filled trade executions")
    total_traded_value: ValueObject = Field(description="Cumulative monetary value of all filled orders")
    turnover: ValueObject = Field(description="Portfolio turnover ratio: total traded value divided by average equity")
    total_fees: ValueObject = Field(description="Cumulative fees and commissions incurred across trades")
    fee_drag_pct: ValueObject = Field(description="Total transaction fees as a percentage of initial starting capital")


class OpenLotItem(BaseModel):
    """Details of an active unliquidated position lot."""

    symbol: str
    buy_date: str
    quantity: int
    buy_price: Decimal
    age_days: int


class HoldingPeriodMetrics(BaseModel):
    """Measures investment horizon using FIFO lot matching."""

    avg_holding_days_closed: ValueObject = Field(description="Average duration (in calendar days) of liquidated lots")
    median_holding_days_closed: ValueObject = Field(description="Median duration (in calendar days) of liquidated lots")
    closed_lot_count: int = Field(description="Number of discrete lots fully or partially liquidated via FIFO matching")
    open_lots: list[OpenLotItem] = Field(default_factory=list, description="Inventory of currently active open lots")
    accounting_note: str = Field(
        default="Profit and loss in M4.3 uses weighted-average cost accounting; holding periods use FIFO lot matching.",
        description="Explicit methodological disclaimer",
    )


class OutcomeStatistics(BaseModel):
    """Measures trade profitability distribution and contribution to returns."""

    realized_pnl: ValueObject = Field(description="Aggregate realized profit or loss from closed trade executions")
    unrealized_pnl: ValueObject = Field(description="Unrealized profit or loss across active holdings at period close")
    closed_trades_count: int = Field(description="Count of sell order executions evaluated")
    win_rate_pct: ValueObject = Field(description="Percentage of closed trades executing at a price above cost basis")
    avg_win: ValueObject = Field(description="Average monetary gain of profitable closed trades")
    avg_loss: ValueObject = Field(description="Average monetary loss of unprofitable closed trades")
    largest_single_stock_contribution: ValueObject = Field(description="Highest single-equity monetary contribution to total return")
    contributing_symbol: str | None = Field(default=None, description="Symbol responsible for largest return contribution")


class DrawdownTimingMetrics(BaseModel):
    """Temporal dynamics of portfolio high-water mark drawdown and recovery."""

    peak_date: str | None = Field(default=None, description="Date of highest portfolio equity prior to the deepest trough")
    trough_date: str | None = Field(default=None, description="Date of lowest portfolio equity during deepest drawdown")
    days_peak_to_trough: int | None = Field(default=None, description="Calendar days elapsed from peak to trough")
    recovered: bool = Field(default=False, description="Whether equity recovered to or above the prior peak by period end")
    days_below_peak: int = Field(default=0, description="Cumulative count of days spent below high-water mark equity")
    max_drawdown_pct: ValueObject = Field(description="Peak-to-trough decline as a percentage of peak equity")


class DayExtremesMetrics(BaseModel):
    """Best and worst single-day equity performance."""

    best_day_date: str | None = Field(default=None, description="Date of largest single-day percentage gain")
    best_day_return_pct: ValueObject = Field(description="Highest daily discrete return percentage")
    worst_day_date: str | None = Field(default=None, description="Date of largest single-day percentage drop")
    worst_day_return_pct: ValueObject = Field(description="Lowest daily discrete return percentage")


class BenchmarkComparison(BaseModel):
    """Comparative performance against Nifty 50 buy-and-hold strategy."""

    benchmark_symbol: str = Field(default="NIFTY 50", description="Benchmark index identifier")
    portfolio_return_pct: ValueObject = Field(description="Portfolio total return percentage over the window")
    benchmark_return_pct: ValueObject = Field(description="Buy-and-hold index return over identical window")
    excess_return_pct: ValueObject = Field(description="Alpha: portfolio return minus benchmark return")
    status: str = Field(default="AVAILABLE", description="AVAILABLE or UNAVAILABLE")
    reason: str | None = Field(default=None, description="Reason if benchmark comparison is UNAVAILABLE")


class BehaviourAnalyticsResponse(BaseModel):
    """Comprehensive behaviour analytics report with deterministic derivation and citations."""

    portfolio_id: str
    period_from: str
    period_to: str
    base_currency: str = "INR"
    concentration: ConcentrationMetrics
    trading_activity: TradingActivityMetrics
    holding_periods: HoldingPeriodMetrics
    outcomes: OutcomeStatistics
    drawdown_timing: DrawdownTimingMetrics
    day_extremes: DayExtremesMetrics
    benchmark: BenchmarkComparison
    citations: dict[str, Any] = Field(
        default_factory=dict,
        description="Map of concise value IDs (v1, v2...) to metric descriptions and values for AI grounding",
    )
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Session Fact Pack Contract (AI Debrief & JSON Export)
# ---------------------------------------------------------------------------


class TradeFactItem(BaseModel):
    order_id: str
    symbol: str
    side: str
    quantity: int
    price: Decimal
    fee: Decimal
    trade_date: str
    total_value: Decimal


class PositionFactItem(BaseModel):
    symbol: str
    quantity: int
    avg_cost: Decimal
    last_price: Decimal | None
    market_value: Decimal
    weight_pct: Decimal


class DecisionFactItem(BaseModel):
    """Point-in-time learner decision snapshot for debrief grounding."""

    order_id: str
    symbol: str
    side: str
    quantity: int
    price: Decimal
    trade_date: str
    reasons: list[str] = Field(default_factory=list)
    planned_holding_period: str | None = None
    private_note: str | None = None  # None unless user opted in; masked for PII
    weight_before_pct: Decimal
    weight_after_pct: Decimal
    preview_metrics: dict[str, Any] = Field(default_factory=dict)


class SessionFactPack(BaseModel):
    """Compact, strictly grounded session fact pack tailored for LLM debrief and user download."""

    schema_version: str = Field(default="2.0.0", description="Contract version tag")
    hashed_user_id: str = Field(description="SHA-256 hashed owner session ID (zero PII)")
    portfolio_id: str
    tier: str = Field(default="BEGINNER", description="BEGINNER or EXPERT presentation mode")
    period: dict[str, str] = Field(description="Start and end evaluation dates")
    settings: dict[str, Any] = Field(description="Starting capital, currency, and fee configurations")
    headline_analytics: dict[str, Any] = Field(description="M4.3 headline equity, returns, drawdown, and volatility")
    behaviour_metrics: dict[str, Any] = Field(description="Concentration, turnover, holding periods, and outcomes")
    attribution_summary: dict[str, Any] | None = Field(default=None, description="M4.8 return attribution and decomposition")
    baseline_comparisons: dict[str, Any] | None = Field(default=None, description="M4.8 multi-baseline comparisons")
    decision_snapshots: list[DecisionFactItem] = Field(default_factory=list, description="M4.9 decision journal records")
    notes_included: bool = Field(default=False, description="Whether private notes were included in debrief generation")
    largest_trades: list[TradeFactItem] = Field(default_factory=list, description="Top 5 trades by monetary value")
    largest_positions: list[PositionFactItem] = Field(default_factory=list, description="Top 3 active positions at period close")
    data_gaps: list[str] = Field(default_factory=list, description="Documented missing dates, stale quotes, or gaps")
    allowed_glossary_terms: list[str] = Field(
        default_factory=list,
        description="Restricted whitelist of financial concept IDs allowed for AI educational debrief",
    )
    citations: dict[str, Any] = Field(
        default_factory=dict,
        description="Index of concise citation tags (v1, v2...) mapped to exact verified metrics",
    )

