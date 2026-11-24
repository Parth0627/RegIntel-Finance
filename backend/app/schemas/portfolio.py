"""Pydantic schemas for Module 4: Virtual Portfolio Simulation.

Strictly adheres to:
- Part A4: Deterministic Math, Decimal precision with ROUND_HALF_UP.
- Whole share quantities (Integer > 0).
- Standard ResponseEnvelope compatibility.
"""

from datetime import datetime
from decimal import Decimal
from typing import Annotated
from pydantic import BaseModel, Field

from app.models.portfolio import OrderSide, OrderStatus, PortfolioMode


class CreatePortfolioRequest(BaseModel):
    """Payload to initialize a new virtual simulation portfolio."""

    owner_session_id: str | None = Field(
        default=None,
        description="Session or user identifier owning the portfolio (auto-generated if omitted)",
    )
    starting_cash: Decimal | None = Field(
        default=Decimal("1000000.00"),
        description="Initial virtual cash balance (defaults to INR 10,00,000 / 10 Lakhs)",
        ge=Decimal("0.00"),
    )
    base_currency: str = Field(
        default="INR",
        description="Base currency code for all cash balances",
    )
    mode: PortfolioMode = Field(
        default=PortfolioMode.LIVE_PRACTICE,
        description="Operational mode: LIVE_PRACTICE or REPLAY",
    )
    scenario_id: str | None = Field(
        default=None,
        description="Optional scenario identifier when mode is REPLAY",
    )


class HoldingResponse(BaseModel):
    """Current position held in a single equity symbol."""

    symbol: str = Field(description="Equity ticker symbol")
    quantity: int = Field(description="Total whole shares currently held", ge=0)
    total_cost: Decimal = Field(description="Cumulative acquisition cost including buy fees")
    avg_cost: Decimal = Field(description="Weighted average cost per share")


class PortfolioResponse(BaseModel):
    """Portfolio state representation including cash and active holdings."""

    portfolio_id: str
    owner_session_id: str
    base_currency: str
    starting_cash: Decimal
    cash: Decimal
    created_at: datetime
    version: int
    mode: str = "LIVE_PRACTICE"
    scenario_id: str | None = None
    sim_start: str | None = None
    sim_end: str | None = None
    sim_date: str | None = None
    is_finished: bool = False
    view_date: str | None = None
    holdings: list[HoldingResponse] = Field(default_factory=list)


class ReplayStepRequest(BaseModel):
    """Payload to advance simulation time in a replay portfolio."""

    action: str = Field(
        ...,
        description="'next_day', 'next_week', 'next_month', 'skip_to_date', 'finish'",
    )
    target_date: str | None = Field(
        default=None,
        description="Target date in YYYY-MM-DD format (required for 'skip_to_date')",
    )


class ReplayStepResponse(BaseModel):
    """Result of advancing the simulation clock."""

    action: str
    sim_date: str
    sim_start: str
    sim_end: str
    is_finished: bool
    day_index: int
    total_days: int
    scenario_id: str | None = None
    revealed_notes: str | None = None
    data_quality_notes: str | None = None


class ReplayScenarioSummary(BaseModel):
    """Metadata summary of a historical replay scenario."""

    scenario_id: str
    title: str
    description: str
    start_date: str
    end_date: str
    trading_days: int
    universe: list[str] = Field(default_factory=list)
    benchmark_symbol: str
    notes: str | None = None
    data_quality_notes: str


class CreateOrderRequest(BaseModel):
    """Payload to place a simulated market order against dated price snapshots."""

    client_order_id: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Idempotent client request identifier (UUID or custom request ID)",
    )
    symbol: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Ticker symbol of the security to trade (e.g. WAAREEENER, PREMIERENE)",
    )
    side: OrderSide = Field(
        ...,
        description="Order direction: BUY or SELL",
    )
    quantity: int = Field(
        ...,
        gt=0,
        description="Whole share quantity to execute (must be an integer > 0; no fractional shares)",
    )
    as_of_date: str = Field(
        ...,
        description="Explicit trade/quote date for deterministic simulation (YYYY-MM-DD)",
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    )
    reasons: list[str] = Field(
        default_factory=list,
        description="Optional decision reasons: UNDERSTAND_BUSINESS, PRICE_RELATIVE_TO_PROFIT, EXPECT_GROWTH, SPREAD_MONEY, HEARD_ABOUT_IT, PRICE_MOVED_RECENTLY, PRACTISING, OTHER",
    )
    planned_holding_period: str | None = Field(
        default=None,
        description="Optional expected horizon: DAYS, WEEKS, MONTHS, NOT_SURE",
    )
    private_note: str | None = Field(
        default=None,
        description="Optional private learner reflection note (never shared unless opted-in)",
        max_length=2000,
    )


class DecisionSnapshotResponse(BaseModel):
    """Immutable record of learner intent and market context when the order was submitted."""

    snapshot_id: str
    order_id: str
    portfolio_id: str
    symbol: str
    side: OrderSide
    quantity: int
    reasons: list[str] = Field(default_factory=list)
    planned_holding_period: str | None = None
    private_note: str | None = None
    price_at_order: Decimal
    as_of_date: str
    preview_metrics: dict = Field(default_factory=dict)
    weight_before_pct: Decimal
    weight_after_pct: Decimal
    cash_before: Decimal
    cash_after: Decimal
    created_at: datetime


class OrderFillResponse(BaseModel):
    """Execution receipt returned after order evaluation."""

    order_id: str
    portfolio_id: str
    client_order_id: str
    symbol: str
    side: OrderSide
    quantity: int
    execution_price: Decimal | None = None
    fee: Decimal = Decimal("0.00")
    status: OrderStatus
    reject_reason: str | None = None
    quote_id: str | None = None
    quote_date: str | None = None
    cash_after: Decimal
    holding: HoldingResponse | None = None
    decision_snapshot: DecisionSnapshotResponse | None = None
    warnings: list[str] = Field(default_factory=list)


class OrderItemResponse(BaseModel):
    """Historical trade order record for audit and simulation log."""

    order_id: str
    portfolio_id: str
    client_order_id: str
    symbol: str
    side: OrderSide
    quantity: int
    execution_price: Decimal | None = None
    fee: Decimal = Decimal("0.00")
    status: OrderStatus
    reject_reason: str | None = None
    quote_id: str | None = None
    quote_date: str
    created_at: datetime


class OrderPreviewRequest(BaseModel):
    """Payload to simulate/preview order execution prior to submission."""

    symbol: str = Field(min_length=1, max_length=50)
    side: OrderSide
    quantity: int = Field(gt=0)
    as_of_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class OrderPreviewResponse(BaseModel):
    """Projected execution details, fees, cash balance, and rejection checks."""

    symbol: str
    side: OrderSide
    quantity: int
    as_of_date: str
    price: Decimal | None = None
    quote_id: str | None = None
    quote_date: str | None = None
    source: str = "NSE closing price bars via DatedQuoteService"
    fee: Decimal = Decimal("0.00")
    gross_amount: Decimal = Decimal("0.00")
    net_amount: Decimal = Decimal("0.00")
    cash_before: Decimal
    cash_after: Decimal
    holding_qty_before: int
    holding_qty_after: int
    is_executable: bool
    reject_reason: str | None = None
    is_stale: bool = False
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# M4.3: Portfolio Analytics, Valuation & Risk Schemas
# ---------------------------------------------------------------------------


class HoldingAnalyticsItem(BaseModel):
    """Detailed valuation, average cost, and unrealized P/L for a held equity."""

    symbol: str = Field(description="Equity ticker symbol")
    quantity: int = Field(description="Number of shares held", ge=0)
    avg_cost: Decimal = Field(description="Weighted average cost per share")
    last_price: Decimal | None = Field(default=None, description="Mark-to-market closing price")
    total_cost: Decimal = Field(description="Total acquisition cost of held shares")
    market_value: Decimal = Field(description="Current market value (quantity * last_price)")
    unrealized_pnl: Decimal = Field(description="Unrealized profit/loss amount")
    unrealized_pnl_pct: Decimal = Field(description="Unrealized profit/loss percentage")
    allocation_pct: Decimal = Field(description="Percentage weight in total portfolio equity")
    quote_date: str | None = Field(default=None, description="Trade date of the valuation quote")
    is_stale: bool = Field(default=False, description="Whether price quote is older than execution date")


class AllocationItem(BaseModel):
    """Asset weight breakdown across cash and individual equities."""

    asset_name: str = Field(description="Asset label: CASH or ticker symbol")
    asset_type: str = Field(description="CASH or EQUITY")
    market_value: Decimal = Field(description="Monetary value in base currency")
    weight_pct: Decimal = Field(description="Portfolio allocation weight percentage")


class EquityCurvePoint(BaseModel):
    """Single time-series point along the portfolio equity valuation curve."""

    date: str = Field(description="Timeline date (YYYY-MM-DD)")
    equity: Decimal = Field(description="Total portfolio equity (cash + invested holdings)")
    cash: Decimal = Field(description="Cash balance on date")
    invested_value: Decimal = Field(description="Aggregate market value of equity holdings")
    daily_return_pct: Decimal | None = Field(
        default=None, description="Day-over-day return percentage (None for initial date)"
    )
    peak_equity: Decimal = Field(description="High-water mark equity up to this date")
    drawdown_pct: Decimal = Field(
        default=Decimal("0.00"), description="Percentage drawdown from previous peak"
    )
    snapshot_version: str = Field(default="v1.0-pilot", description="Data version provenance")


class StatisticItem(BaseModel):
    """Statistical metric with documented availability and computation rules."""

    metric_id: str
    label: str
    value: Decimal | None = None
    unit: str = Field(description="PERCENT, CURRENCY, or RATIO")
    status: str = Field(description="AVAILABLE or UNAVAILABLE")
    reason: str | None = Field(default=None, description="Explanation when status is UNAVAILABLE")
    assumption: str | None = Field(default=None, description="Underlying frequency or math assumptions")


class PortfolioAnalyticsResponse(BaseModel):
    """Comprehensive portfolio analytics, returns, drawdown, allocation, and risk metrics."""

    portfolio_id: str
    as_of_date: str
    base_currency: str = "INR"
    starting_cash: Decimal
    current_cash: Decimal
    invested_value: Decimal
    total_equity: Decimal
    total_return_amount: Decimal
    total_return_pct: Decimal
    annualized_volatility: StatisticItem
    max_drawdown_pct: Decimal
    allocation: list[AllocationItem] = Field(default_factory=list)
    holdings: list[HoldingAnalyticsItem] = Field(default_factory=list)
    equity_curve: list[EquityCurvePoint] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


