"""Pydantic schemas for Module 4.8: Portfolio Return Attribution and Baselines.

Adheres strictly to:
- Part A4: Deterministic Math, Decimal types.
- Rule 1 & 2: ValueObject encapsulation with ProvenanceClass.DERIVED and QualityFlag annotations.
- Minimum data rules: typed reasons when data is insufficient (never 0 or invented).
- Part A7: Educational, non-judgmental explanations without advice or grading.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any
from pydantic import BaseModel, Field

from app.schemas.values import ProvenanceClass, QualityFlag, ValueObject


class HoldingContributionItem(BaseModel):
    """Return contribution and weight trajectory for an individual held stock."""

    symbol: str = Field(description="Stock ticker symbol")
    company_name: str | None = Field(default=None, description="Full registered entity name")
    start_weight_pct: ValueObject = Field(description="Weight of holding at start of evaluation window")
    end_weight_pct: ValueObject = Field(description="Weight of holding at end of evaluation window")
    avg_weight_pct: ValueObject = Field(description="Time-weighted average allocation weight during window")
    stock_return_pct: ValueObject = Field(description="Price return of the individual stock over the window")
    contribution_pct: ValueObject = Field(description="Cumulative return contribution to portfolio (points)")
    plain_reading: str = Field(description="Deterministic non-judgmental plain English reading")


class MarketMoveSplitItem(BaseModel):
    """Decomposition of stock or portfolio return into market-explained and stock-own components."""

    symbol: str = Field(description="Stock symbol or 'PORTFOLIO'")
    is_portfolio: bool = Field(default=False, description="True if evaluating total portfolio, False for individual stock")
    beta: ValueObject = Field(description="Estimated beta against Nifty 50 over trailing 250 trading days")
    beta_observations: int = Field(default=0, description="Number of paired trading day observations used for beta")
    beta_window_days: int = Field(default=250, description="Historical trading day evaluation window")
    benchmark_return_pct: ValueObject = Field(description="Nifty 50 benchmark return over the chosen window")
    market_explained_pct: ValueObject = Field(description="Return component typically explained by market move (beta * market_return)")
    stock_own_pct: ValueObject = Field(description="Residual stock-own idiosyncratic return component")
    is_available: bool = Field(default=True, description="False if fewer than 200 trading days exist")
    unavailable_reason: str | None = Field(default=None, description="Reason if beta calculation is unavailable")
    plain_reading: str = Field(description="Deterministic non-judgmental explanation")


class BenchmarkDecomposition(BaseModel):
    """Decomposition of excess return versus Nifty 50 benchmark."""

    portfolio_return_pct: ValueObject = Field(description="Portfolio total return over the window")
    benchmark_return_pct: ValueObject = Field(description="Nifty 50 benchmark return over the window")
    total_difference_pct: ValueObject = Field(description="Total difference: portfolio return minus benchmark return")
    cash_impact_pct: ValueObject = Field(description="Cash allocation effect: drag when market rose, cushion when market fell")
    cash_impact_type: str = Field(description="'CASH_DRAG', 'CASH_CUSHION', or 'NEUTRAL'")
    fee_drag_pct: ValueObject = Field(description="Transaction friction costs as percentage of starting capital")
    stock_selection_timing_pct: ValueObject = Field(description="Residual return attributable to stock choices and execution timing")
    plain_reading: str = Field(description="Deterministic non-judgmental explanation of components")


class BaselinePoint(BaseModel):
    """Daily equity trajectory comparing portfolio against reference baselines."""

    date: str = Field(description="Trading date in YYYY-MM-DD format")
    portfolio_equity: Decimal = Field(description="Actual mark-to-market portfolio equity")
    nifty_equity: Decimal | None = Field(default=None, description="Rebased Nifty 50 buy-and-hold equity")
    first_buys_equity: Decimal | None = Field(default=None, description="Holdings created on first trading day left untouched")
    cash_equity: Decimal = Field(description="Fixed starting cash baseline")


class BaselineComparison(BaseModel):
    """Multi-baseline performance comparison isolating the effect of subsequent trading."""

    first_trade_date: str | None = Field(default=None, description="Date of first filled trade execution")
    portfolio_return_pct: ValueObject = Field(description="Actual portfolio total return")
    nifty_return_pct: ValueObject = Field(description="Nifty 50 buy-and-hold return over same window")
    first_buys_return_pct: ValueObject = Field(description="Return if first day's buys were kept untouched")
    cash_return_pct: ValueObject = Field(description="Cash baseline return (0.00%)")
    later_trading_impact_pct: ValueObject = Field(description="Actual return minus first buys untouched return")
    plain_reading: str = Field(description="Deterministic non-judgmental comparison statement")
    series: list[BaselinePoint] = Field(default_factory=list, description="Chronological daily baseline trajectory")


class PortfolioAttributionResponse(BaseModel):
    """Institutional return attribution and baseline evaluation response payload."""

    portfolio_id: str
    owner_session_id: str
    base_currency: str
    window_from: str
    window_to: str
    as_of: str
    total_return_pct: ValueObject
    fee_drag_pct: ValueObject
    reconciliation_diff_pct: ValueObject
    contributions: list[HoldingContributionItem]
    move_vs_market: list[MarketMoveSplitItem]
    benchmark_decomposition: BenchmarkDecomposition
    baselines: BaselineComparison
    warnings: list[str] = Field(default_factory=list)
    citations: dict[str, Any] = Field(default_factory=dict)
