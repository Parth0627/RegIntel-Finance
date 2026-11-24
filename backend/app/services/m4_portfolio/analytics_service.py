"""Virtual Portfolio Simulation - Portfolio Analytics & Valuation Engine (Module 4.3).

Provides deterministic portfolio performance evaluation:
1. Equity V_t = cash_t + sum(q_{i,t} * p_{i,t}) using dated price snapshots.
2. Return = V_t / V_0 - 1 (fixed starting balance, zero external cash flows).
3. Daily returns r_t = V_t / V_{t-1} - 1.
4. Annualized Volatility = sample_std_dev(r_t) * sqrt(252).
   - Labelled UNAVAILABLE when observations < 3.
5. Max Drawdown = max_t(1 - V_t / max_{u<=t} V_u).
6. Allocation breakdown by cash and held equity positions.
7. Mark-to-market holdings table with unrealized P/L and cost basis.
8. Daily equity curve series with quote dates and snapshot provenance.
9. Explicit missing/stale price warnings (no silent forward-fill).
"""

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import math
import statistics
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.models.portfolio import Holding, LedgerEntry, Order, Portfolio
from app.schemas.portfolio import (
    AllocationItem,
    EquityCurvePoint,
    HoldingAnalyticsItem,
    PortfolioAnalyticsResponse,
    StatisticItem,
)
from app.services.m4_portfolio.quote_service import DatedQuoteService

PAISA = Decimal("0.01")
RATIO_PRECISION = Decimal("0.000001")


class PortfolioAnalyticsService:
    """Service to compute deterministic portfolio analytics, returns, and drawdown trajectories."""

    @classmethod
    def get_analytics(
        cls,
        session: Session,
        portfolio_id: str,
        as_of_date_str: str | None = None,
    ) -> PortfolioAnalyticsResponse:
        """Calculates comprehensive portfolio analytics as of specified date."""
        portfolio = session.scalar(
            select(Portfolio).where(Portfolio.portfolio_id == portfolio_id)
        )
        if not portfolio:
            raise ValueError(f"Portfolio '{portfolio_id}' not found")

        # 1. Determine Evaluation Date
        if as_of_date_str:
            try:
                target_date = datetime.strptime(as_of_date_str, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError(f"Invalid as_of_date format: '{as_of_date_str}'. Expected YYYY-MM-DD.")
        else:
            # Default to latest trade date in ledger or portfolio creation date
            latest_bar_date = session.scalar(select(func.max(PriceBar.trade_date)))
            target_date = latest_bar_date or portfolio.created_at.date()

        as_of_iso = str(target_date)
        warnings: list[str] = []

        # 2. Reconstruct Portfolio State (Cash & Holdings) up to target_date
        # Retrieve all ledger entries up to target_date
        entries = session.scalars(
            select(LedgerEntry)
            .join(Order, LedgerEntry.order_id == Order.order_id)
            .where(
                LedgerEntry.portfolio_id == portfolio_id,
                func.substr(Order.quote_date, 1, 10) <= as_of_iso,
            )
            .order_by(Order.quote_date.asc(), LedgerEntry.created_at.asc())
        ).all()

        running_cash = portfolio.starting_cash
        holding_qty: dict[str, int] = defaultdict(int)
        holding_cost: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))

        for entry in entries:
            running_cash += entry.cash_delta
            order = entry.order
            if order:
                sym = order.symbol
                if entry.qty_delta > 0:
                    # BUY: add shares and total cost (notional + fee)
                    gross = entry.price * Decimal(str(entry.qty_delta))
                    total_buy_cost = gross + entry.fee
                    holding_qty[sym] += entry.qty_delta
                    holding_cost[sym] += total_buy_cost
                elif entry.qty_delta < 0:
                    # SELL: remove proportional cost
                    sell_qty = abs(entry.qty_delta)
                    held_prior = holding_qty[sym]
                    if held_prior > 0:
                        cost_removed = (
                            holding_cost[sym] * Decimal(str(sell_qty)) / Decimal(str(held_prior))
                        ).quantize(PAISA, ROUND_HALF_UP)
                        holding_cost[sym] = max(Decimal("0.00"), holding_cost[sym] - cost_removed)
                    holding_qty[sym] -= sell_qty
                    if holding_qty[sym] == 0:
                        holding_cost[sym] = Decimal("0.00")

        # 3. Mark Active Holdings to Market on target_date
        active_symbols = sorted([sym for sym, qty in holding_qty.items() if qty > 0])
        holding_items: list[HoldingAnalyticsItem] = []
        invested_market_value = Decimal("0.00")

        for sym in active_symbols:
            qty = holding_qty[sym]
            t_cost = holding_cost[sym].quantize(PAISA, ROUND_HALF_UP)
            avg_c = (t_cost / Decimal(str(qty))).quantize(PAISA, ROUND_HALF_UP) if qty > 0 else Decimal("0.00")

            quote_res = DatedQuoteService.get_dated_quote(
                session=session,
                symbol=sym,
                as_of_date_str=as_of_iso,
            )

            if quote_res.is_valid and quote_res.price is not None:
                last_p = quote_res.price
                mkt_val = (Decimal(str(qty)) * last_p).quantize(PAISA, ROUND_HALF_UP)
                unrealized = mkt_val - t_cost
                unrealized_pct = (
                    ((unrealized / t_cost) * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
                    if t_cost > 0
                    else Decimal("0.00")
                )
                q_date = quote_res.quote_date
                stale = quote_res.is_stale

                if quote_res.warnings:
                    warnings.extend(quote_res.warnings)
            else:
                last_p = None
                mkt_val = t_cost  # Fallback to book cost if price unavailable
                unrealized = Decimal("0.00")
                unrealized_pct = Decimal("0.00")
                q_date = None
                stale = True
                warnings.append(
                    f"MISSING_PRICE: No verified quote for {sym} on or before {as_of_iso}. Valuation uses book cost."
                )

            invested_market_value += mkt_val
            holding_items.append(
                HoldingAnalyticsItem(
                    symbol=sym,
                    quantity=qty,
                    avg_cost=avg_c,
                    last_price=last_p,
                    total_cost=t_cost,
                    market_value=mkt_val,
                    unrealized_pnl=unrealized,
                    unrealized_pnl_pct=unrealized_pct,
                    allocation_pct=Decimal("0.00"),  # Populated after total equity computed
                    quote_date=q_date,
                    is_stale=stale,
                )
            )

        # 4. Total Equity & Returns
        current_cash = running_cash.quantize(PAISA, ROUND_HALF_UP)
        total_equity = (current_cash + invested_market_value).quantize(PAISA, ROUND_HALF_UP)
        starting_cash = portfolio.starting_cash.quantize(PAISA, ROUND_HALF_UP)

        total_return_amount = (total_equity - starting_cash).quantize(PAISA, ROUND_HALF_UP)
        total_return_pct = (
            ((total_equity / starting_cash - Decimal("1.0")) * Decimal("100.0")).quantize(
                PAISA, ROUND_HALF_UP
            )
            if starting_cash > 0
            else Decimal("0.00")
        )

        # Update holdings allocation percentages
        for item in holding_items:
            if total_equity > 0:
                item.allocation_pct = (
                    (item.market_value / total_equity) * Decimal("100.0")
                ).quantize(PAISA, ROUND_HALF_UP)

        # 5. Asset Allocation Breakdown
        allocation: list[AllocationItem] = []
        cash_weight = (
            ((current_cash / total_equity) * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
            if total_equity > 0
            else Decimal("100.00")
        )
        allocation.append(
            AllocationItem(
                asset_name="CASH",
                asset_type="CASH",
                market_value=current_cash,
                weight_pct=cash_weight,
            )
        )
        for item in holding_items:
            allocation.append(
                AllocationItem(
                    asset_name=item.symbol,
                    asset_type="EQUITY",
                    market_value=item.market_value,
                    weight_pct=item.allocation_pct,
                )
            )

        # Largest-remainder residual adjustment to guarantee weights sum strictly to 100.00%
        if allocation and total_equity > 0:
            alloc_sum = sum(a.weight_pct for a in allocation)
            residual = Decimal("100.00") - alloc_sum
            if residual != Decimal("0.00"):
                largest = max(allocation, key=lambda a: a.weight_pct)
                largest.weight_pct += residual

        # 6. Build Daily Equity Curve Series & Risk Statistics
        equity_curve, volatility_stat, max_drawdown_pct = cls._build_equity_curve_and_risk(
            session=session,
            portfolio=portfolio,
            target_date=target_date,
        )

        settings = get_settings()

        return PortfolioAnalyticsResponse(
            portfolio_id=portfolio.portfolio_id,
            as_of_date=as_of_iso,
            base_currency=portfolio.base_currency,
            starting_cash=starting_cash,
            current_cash=current_cash,
            invested_value=invested_market_value,
            total_equity=total_equity,
            total_return_amount=total_return_amount,
            total_return_pct=total_return_pct,
            annualized_volatility=volatility_stat,
            max_drawdown_pct=max_drawdown_pct,
            allocation=allocation,
            holdings=holding_items,
            equity_curve=equity_curve,
            warnings=warnings,
        )

    @classmethod
    def _build_equity_curve_and_risk(
        cls,
        session: Session,
        portfolio: Portfolio,
        target_date: date,
    ) -> tuple[list[EquityCurvePoint], StatisticItem, Decimal]:
        """Constructs historical daily equity series and computes volatility & maximum drawdown."""
        # A. Collect all distinct trade / quote dates up to target_date
        orders = session.scalars(
            select(Order)
            .where(
                Order.portfolio_id == portfolio.portfolio_id,
                Order.status == "FILLED",
            )
            .order_by(Order.quote_date.asc())
        ).all()

        date_set: set[date] = {portfolio.created_at.date()}
        for o in orders:
            try:
                dt = datetime.strptime(o.quote_date[:10], "%Y-%m-%d").date()
                if dt <= target_date:
                    date_set.add(dt)
            except ValueError:
                pass

        # Also collect price bar dates for any instrument traded
        traded_symbols = {o.symbol for o in orders}
        if traded_symbols:
            inst_ids = session.scalars(
                select(Instrument.instrument_id).where(Instrument.symbol.in_(traded_symbols))
            ).all()
            if inst_ids:
                bar_dates = session.scalars(
                    select(PriceBar.trade_date)
                    .where(
                        PriceBar.instrument_id.in_(inst_ids),
                        PriceBar.trade_date <= target_date,
                    )
                    .distinct()
                ).all()
                for bd in bar_dates:
                    if bd >= portfolio.created_at.date():
                        date_set.add(bd)

        # Ensure target_date is included
        date_set.add(target_date)
        sorted_dates = sorted(list(date_set))

        # B. Iterate timeline step by step
        equity_curve: list[EquityCurvePoint] = []
        peak_equity = Decimal("0.00")
        prev_equity: Decimal | None = None
        daily_returns: list[float] = []

        settings = get_settings()
        version_tag = getattr(settings, "CORPUS_VERSION", "v1.0-pilot")

        for d in sorted_dates:
            d_str = str(d)

            # Cash and holdings as of date d
            sub_entries = session.scalars(
                select(LedgerEntry)
                .join(Order, LedgerEntry.order_id == Order.order_id)
                .where(
                    LedgerEntry.portfolio_id == portfolio.portfolio_id,
                    func.substr(Order.quote_date, 1, 10) <= d_str,
                )
            ).all()

            d_cash = portfolio.starting_cash
            d_holdings: dict[str, int] = defaultdict(int)
            for entry in sub_entries:
                d_cash += entry.cash_delta
                if entry.order:
                    d_holdings[entry.order.symbol] += entry.qty_delta

            # Invested value as of date d
            d_invested = Decimal("0.00")
            for sym, q in d_holdings.items():
                if q > 0:
                    q_res = DatedQuoteService.get_dated_quote(
                        session=session,
                        symbol=sym,
                        as_of_date_str=d_str,
                    )
                    if q_res.is_valid and q_res.price is not None:
                        d_invested += Decimal(str(q)) * q_res.price

            d_equity = (d_cash + d_invested).quantize(PAISA, ROUND_HALF_UP)
            d_cash_q = d_cash.quantize(PAISA, ROUND_HALF_UP)
            d_invested_q = d_invested.quantize(PAISA, ROUND_HALF_UP)

            # High-water mark
            if d_equity > peak_equity:
                peak_equity = d_equity

            # Drawdown
            if peak_equity > Decimal("0.00"):
                drawdown_pct = (
                    ((peak_equity - d_equity) / peak_equity) * Decimal("100.0")
                ).quantize(PAISA, ROUND_HALF_UP)
            else:
                drawdown_pct = Decimal("0.00")

            # Daily return r_t = (V_t - V_{t-1}) / V_{t-1}
            daily_ret_pct = None
            if prev_equity is not None and prev_equity > Decimal("0.00"):
                diff = d_equity - prev_equity
                ret_val = (diff / prev_equity)
                daily_ret_pct = (ret_val * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
                daily_returns.append(float(ret_val))

            equity_curve.append(
                EquityCurvePoint(
                    date=d_str,
                    equity=d_equity,
                    cash=d_cash_q,
                    invested_value=d_invested_q,
                    daily_return_pct=daily_ret_pct,
                    peak_equity=peak_equity,
                    drawdown_pct=drawdown_pct,
                    snapshot_version=version_tag,
                )
            )

            prev_equity = d_equity

        # C. Max Drawdown across timeline
        max_drawdown_pct = Decimal("0.00")
        if equity_curve:
            max_drawdown_pct = max(pt.drawdown_pct for pt in equity_curve)

        # D. Volatility Metric Calculation
        num_obs = len(daily_returns)
        if num_obs < 3:
            volatility_stat = StatisticItem(
                metric_id="annualized_volatility",
                label="Annualized Volatility (Daily)",
                value=None,
                unit="PERCENT",
                status="UNAVAILABLE",
                reason=f"Fewer than 3 return observations available (observed: {num_obs})",
                assumption="Requires >= 3 daily returns; annualized via sample std dev * sqrt(252)",
            )
        else:
            sample_std = statistics.stdev(daily_returns)
            ann_vol = sample_std * math.sqrt(252.0) * 100.0
            volatility_stat = StatisticItem(
                metric_id="annualized_volatility",
                label="Annualized Volatility (Daily)",
                value=Decimal(str(ann_vol)).quantize(PAISA, ROUND_HALF_UP),
                unit="PERCENT",
                status="AVAILABLE",
                reason=None,
                assumption="Sample standard deviation of daily discrete returns annualized via sqrt(252)",
            )

        return equity_curve, volatility_stat, max_drawdown_pct
