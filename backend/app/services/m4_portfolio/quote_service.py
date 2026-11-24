"""Dated Quote Adapter for Virtual Portfolio Execution (Module 4.2).

Retrieves verified historical closing prices for an explicit as_of date.
Strict invariants:
- Never execute at an invented price.
- Reject missing quotes with typed reason MISSING_QUOTE.
- Reject stale quotes exceeding staleness threshold (default: 5 calendar days) with STALE_QUOTE_EXCEEDED.
- Surface warning STALE_QUOTE when execution uses a quote within the permissible staleness window.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.instruments import Instrument
from app.models.market import PriceBar, QuoteSnapshot


@dataclass
class DatedQuoteResult:
    """Outcome of a historical quote lookup."""

    price: Decimal | None
    quote_id: str | None
    quote_date: str | None
    is_stale: bool
    error_reason: str | None
    warnings: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """Indicates whether an actionable execution price was verified."""
        return self.price is not None and self.error_reason is None


class DatedQuoteService:
    """Service to look up verified price bars and quotes for portfolio order execution."""

    DEFAULT_STALENESS_THRESHOLD_DAYS: int = 5

    @classmethod
    def get_dated_quote(
        cls,
        session: Session,
        symbol: str,
        as_of_date_str: str,
        staleness_threshold_days: int | None = None,
    ) -> DatedQuoteResult:
        """Finds the applicable closing price for symbol on or before as_of_date_str."""
        threshold = (
            staleness_threshold_days
            if staleness_threshold_days is not None
            else cls.DEFAULT_STALENESS_THRESHOLD_DAYS
        )

        if isinstance(as_of_date_str, date):
            target_date = as_of_date_str
        else:
            try:
                target_date = datetime.strptime(str(as_of_date_str), "%Y-%m-%d").date()
            except ValueError:
                return DatedQuoteResult(
                    price=None,
                    quote_id=None,
                    quote_date=None,
                    is_stale=False,
                    error_reason=f"INVALID_DATE_FORMAT: '{as_of_date_str}' is not in YYYY-MM-DD format",
                )

        # 1. Resolve Instrument
        clean_symbol = symbol.strip().upper()
        inst = session.scalar(
            select(Instrument).where(func.upper(Instrument.symbol) == clean_symbol)
        )
        if not inst:
            return DatedQuoteResult(
                price=None,
                quote_id=None,
                quote_date=None,
                is_stale=False,
                error_reason=f"UNKNOWN_SYMBOL: Security '{clean_symbol}' not found in registered universe",
            )

        # 2. Query PriceBar for instrument on or before target_date
        bar = session.scalar(
            select(PriceBar)
            .where(
                PriceBar.instrument_id == inst.instrument_id,
                PriceBar.trade_date <= target_date,
            )
            .order_by(PriceBar.trade_date.desc())
            .limit(1)
        )

        if bar:
            trade_dt = bar.trade_date
            days_diff = (target_date - trade_dt).days

            price_dec = Decimal(str(bar.close)).quantize(Decimal("0.01"))
            if days_diff == 0:
                # Exact date match
                return DatedQuoteResult(
                    price=price_dec,
                    quote_id=bar.bar_id,
                    quote_date=str(trade_dt),
                    is_stale=False,
                    error_reason=None,
                    warnings=[],
                )
            elif days_diff <= threshold:
                # Permissible staleness window (e.g. weekend/market holiday)
                return DatedQuoteResult(
                    price=price_dec,
                    quote_id=bar.bar_id,
                    quote_date=str(trade_dt),
                    is_stale=True,
                    error_reason=None,
                    warnings=[
                        f"STALE_QUOTE: Executed using latest available closing quote from {trade_dt} "
                        f"({days_diff} calendar days prior to {as_of_date_str})"
                    ],
                )
            else:
                # Stale beyond allowed threshold
                return DatedQuoteResult(
                    price=None,
                    quote_id=bar.bar_id,
                    quote_date=str(trade_dt),
                    is_stale=True,
                    error_reason=(
                        f"STALE_QUOTE_EXCEEDED: Most recent verified quote for {clean_symbol} is from "
                        f"{trade_dt}, exceeding the {threshold}-day staleness threshold (delta: {days_diff} days)"
                    ),
                    warnings=[],
                )

        # 3. Check QuoteSnapshot fallback (e.g. current snapshot if target_date is today)
        snapshot = session.scalar(
            select(QuoteSnapshot).where(QuoteSnapshot.instrument_id == inst.instrument_id)
        )
        if snapshot:
            snap_date = snapshot.as_of.date()
            days_diff = (target_date - snap_date).days
            if 0 <= days_diff <= threshold:
                warnings = (
                    [f"STALE_QUOTE: Executed using latest snapshot from {snap_date}"]
                    if days_diff > 0
                    else []
                )
                return DatedQuoteResult(
                    price=snapshot.ltp.quantize(Decimal("0.01")),
                    quote_id=snapshot.quote_id,
                    quote_date=str(snap_date),
                    is_stale=(days_diff > 0),
                    error_reason=None,
                    warnings=warnings,
                )

        # 4. No verified quote in the database
        return DatedQuoteResult(
            price=None,
            quote_id=None,
            quote_date=None,
            is_stale=False,
            error_reason=f"MISSING_QUOTE: No verified price quote available for {clean_symbol} on or before {as_of_date_str}",
            warnings=[],
        )

