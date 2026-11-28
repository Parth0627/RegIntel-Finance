"""Portfolio Behaviour Analytics Service (Module 4.4a).

Computes deterministic, explainable behavioural metrics from existing ledgers,
orders, and daily equity curves. Adheres strictly to:
- Part A4: Deterministic Decimal math with ROUND_HALF_UP.
- Rule 1 & 2: ValueObject encapsulation with ProvenanceClass.DERIVED and QualityFlags.
- FIFO lot matching for holding periods (contrasted with weighted-average cost P&L).
- Minimum data rules: typed reasons when data is insufficient (never 0 or invented).
- Privacy: SHA-256 hashed user ID, zero PII.
"""

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
import logging
import os
import re
import statistics
from typing import Any
import yaml

logger = logging.getLogger(__name__)

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    Portfolio,
)
from app.schemas.portfolio_behaviour import (
    BehaviourAnalyticsResponse,
    BenchmarkComparison,
    ConcentrationMetrics,
    DayExtremesMetrics,
    DrawdownTimingMetrics,
    HoldingPeriodMetrics,
    OpenLotItem,
    OutcomeStatistics,
    PositionFactItem,
    SessionFactPack,
    TradeFactItem,
    TradingActivityMetrics,
)
from app.schemas.values import ProvenanceClass, QualityFlag, ValueObject
from app.services.m4_portfolio.analytics_service import PortfolioAnalyticsService
from app.services.m4_portfolio.quote_service import DatedQuoteService

PAISA = Decimal("0.01")
FOUR_DECIMALS = Decimal("0.0001")


def sanitize_note_pii(text: str | None) -> str | None:
    """Masks personally identifiable information (emails, phones, IDs) via regex."""
    if not text:
        return text
    # Mask emails
    sanitized = re.sub(
        r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
        "[EMAIL]",
        text,
    )
    # Mask phone numbers (Indian & international formats)
    sanitized = re.sub(
        r"(?:\+?91[\-\s]?)?[6-9]\d{9}",
        "[PHONE]",
        sanitized,
    )
    sanitized = re.sub(
        r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b",
        "[PHONE]",
        sanitized,
    )
    # Mask Indian PAN / IDs
    sanitized = re.sub(
        r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
        "[ID]",
        sanitized,
    )
    return sanitized


class PortfolioBehaviourService:

    """Computes deterministic behavioral analytics and compact session fact packs."""

    @classmethod
    def get_behaviour_analytics(
        cls,
        session: Session,
        portfolio_id: str,
        from_date_str: str | None = None,
        to_date_str: str | None = None,
    ) -> BehaviourAnalyticsResponse:
        """Evaluates behavioural measures over the specified timeline window."""
        portfolio = session.scalar(
            select(Portfolio).where(Portfolio.portfolio_id == portfolio_id)
        )
        if not portfolio:
            raise ValueError(f"Portfolio '{portfolio_id}' not found")

        # 1. Resolve timeline window
        port_created_date = portfolio.created_at.date()
        earliest_order_date_str = session.scalar(
            select(func.min(func.substr(Order.quote_date, 1, 10))).where(Order.portfolio_id == portfolio_id)
        )
        earliest_order_date = (
            datetime.strptime(earliest_order_date_str, "%Y-%m-%d").date()
            if earliest_order_date_str
            else None
        )

        if from_date_str:
            try:
                start_date = datetime.strptime(from_date_str, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError(f"Invalid from_date format: '{from_date_str}'. Expected YYYY-MM-DD.")
        else:
            candidates = [port_created_date]
            if earliest_order_date:
                candidates.append(earliest_order_date)
            start_date = min(candidates)

        if to_date_str:
            try:
                end_date = datetime.strptime(to_date_str, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError(f"Invalid to_date format: '{to_date_str}'. Expected YYYY-MM-DD.")
        else:
            latest_bar = session.scalar(select(func.max(PriceBar.trade_date)))
            latest_order_date_str = session.scalar(
                select(func.max(func.substr(Order.quote_date, 1, 10))).where(Order.portfolio_id == portfolio_id)
            )
            candidates = [start_date, port_created_date]
            if latest_bar:
                candidates.append(latest_bar)
            if latest_order_date_str:
                candidates.append(datetime.strptime(latest_order_date_str, "%Y-%m-%d").date())
            end_date = max(candidates)

        if end_date < start_date:
            raise ValueError(f"to_date '{end_date}' cannot be earlier than from_date '{start_date}'")

        from_iso = str(start_date)
        to_iso = str(end_date)
        as_of_now = datetime.now()

        # 2. Retrieve base analytics from M4.3 for end_date
        analytics = PortfolioAnalyticsService.get_analytics(
            session=session,
            portfolio_id=portfolio_id,
            as_of_date_str=to_iso,
        )

        # Filter equity curve to [start_date, end_date]
        window_curve = [
            pt for pt in analytics.equity_curve
            if start_date <= datetime.strptime(pt.date, "%Y-%m-%d").date() <= end_date
        ]
        if not window_curve and analytics.equity_curve:
            window_curve = analytics.equity_curve

        # Retrieve filled orders in window with joined ledger entries
        filled_orders = session.scalars(
            select(Order)
            .options(joinedload(Order.ledger_entry))
            .where(
                Order.portfolio_id == portfolio_id,
                Order.status == "FILLED",
                func.substr(Order.quote_date, 1, 10) >= from_iso,
                func.substr(Order.quote_date, 1, 10) <= to_iso,
            )
            .order_by(Order.quote_date.asc(), Order.created_at.asc())
        ).all()

        # Also retrieve all filled orders since portfolio inception for accurate lot tracking
        all_historical_orders = session.scalars(
            select(Order)
            .options(joinedload(Order.ledger_entry))
            .where(
                Order.portfolio_id == portfolio_id,
                Order.status == "FILLED",
                func.substr(Order.quote_date, 1, 10) <= to_iso,
            )
            .order_by(Order.quote_date.asc(), Order.created_at.asc())
        ).all()

        citations: dict[str, Any] = {}
        v_counter = 1

        def register_val(label: str, vo: ValueObject) -> str:
            nonlocal v_counter
            tag = f"v{v_counter}"
            v_counter += 1
            formatted = f"{vo.value} {vo.unit or ''}".strip() if vo.value is not None else "UNAVAILABLE"
            citations[tag] = {
                "tag": tag,
                "label": label,
                "value": str(vo.value) if vo.value is not None else None,
                "unit": vo.unit,
                "formatted": formatted,
                "provenance": vo.provenance_class.value,
                "reason": vo.reason,
            }
            return tag

        # -------------------------------------------------------------------
        # 3. Concentration Metrics
        # -------------------------------------------------------------------
        max_single_weight = Decimal("0.00")
        days_above_50 = 0
        cash_drag_sum = Decimal("0.00")
        daily_weights_list: list[dict[str, Any]] = []

        for pt in window_curve:
            d_str = pt.date
            eq = pt.equity
            c_val = pt.cash
            cash_w = (c_val / eq * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP) if eq > 0 else Decimal("100.00")
            cash_drag_sum += cash_w

            # Reconstruct stock positions on date d_str
            d_entries = session.scalars(
                select(LedgerEntry)
                .join(Order, LedgerEntry.order_id == Order.order_id)
                .where(
                    LedgerEntry.portfolio_id == portfolio_id,
                    func.substr(Order.quote_date, 1, 10) <= d_str,
                )
            ).all()

            d_holdings: dict[str, int] = defaultdict(int)
            for entry in d_entries:
                if entry.order:
                    d_holdings[entry.order.symbol] += entry.qty_delta

            stock_weights: dict[str, Decimal] = {}
            for sym, q in d_holdings.items():
                if q > 0:
                    q_res = DatedQuoteService.get_dated_quote(session, sym, d_str)
                    p = q_res.price if (q_res.is_valid and q_res.price is not None) else Decimal("0.00")
                    m_val = Decimal(str(q)) * p
                    w = (m_val / eq * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP) if eq > 0 else Decimal("0.00")
                    stock_weights[sym] = w
                    if w > max_single_weight:
                        max_single_weight = w
                    if w > Decimal("50.00"):
                        days_above_50 += 1

            daily_weights_list.append({
                "date": d_str,
                "equity": eq,
                "cash_weight_pct": cash_w,
                "stock_weights_pct": stock_weights,
            })

        num_curve_days = len(window_curve)
        avg_cash_drag = (cash_drag_sum / Decimal(str(num_curve_days))).quantize(PAISA, ROUND_HALF_UP) if num_curve_days > 0 else Decimal("100.00")

        # Top 1, Top 3, and HHI at end date
        end_stock_allocs = [
            a for a in analytics.allocation if a.asset_type == "EQUITY"
        ]
        sorted_end_stocks = sorted(end_stock_allocs, key=lambda a: a.market_value, reverse=True)
        top_1_w = sorted_end_stocks[0].weight_pct if sorted_end_stocks else Decimal("0.00")
        top_3_w = sum(a.weight_pct for a in sorted_end_stocks[:3]) if sorted_end_stocks else Decimal("0.00")

        # HHI: sum of squared fractional weights across ALL assets (cash + equities)
        hhi_val = Decimal("0.0000")
        if analytics.total_equity > Decimal("0.00"):
            for alloc_item in analytics.allocation:
                frac = alloc_item.market_value / analytics.total_equity
                hhi_val += frac * frac
        hhi_val = hhi_val.quantize(FOUR_DECIMALS, ROUND_HALF_UP)

        vo_max_single = ValueObject(
            value=max_single_weight,
            unit="PERCENT",
            source_name="Ledger & Dated Quotes",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_top_1 = ValueObject(
            value=top_1_w,
            unit="PERCENT",
            source_name="Portfolio Allocation",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_top_3 = ValueObject(
            value=top_3_w,
            unit="PERCENT",
            source_name="Portfolio Allocation",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_hhi = ValueObject(
            value=hhi_val,
            unit="RATIO",
            source_name="Herfindahl-Hirschman Index",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_days_above_50 = ValueObject(
            value=Decimal(str(days_above_50)),
            unit="DAYS",
            source_name="Daily Weight Tracking",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_cash_drag = ValueObject(
            value=avg_cash_drag,
            unit="PERCENT",
            source_name="Daily Equity Curve",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )

        register_val("Maximum Single Position Weight", vo_max_single)
        register_val("Top 1 Position Weight", vo_top_1)
        register_val("Top 3 Positions Weight", vo_top_3)
        register_val("Herfindahl Index", vo_hhi)
        register_val("Days Above 50% in One Stock", vo_days_above_50)
        register_val("Average Cash Drag", vo_cash_drag)

        concentration = ConcentrationMetrics(
            max_single_position_weight=vo_max_single,
            top_1_weight=vo_top_1,
            top_3_weight=vo_top_3,
            herfindahl_index=vo_hhi,
            days_above_50pct_single_stock=vo_days_above_50,
            cash_drag_pct=vo_cash_drag,
            daily_holding_weights=daily_weights_list,
        )

        # -------------------------------------------------------------------
        # 4. Trading Activity Metrics
        # -------------------------------------------------------------------
        trade_count = len(filled_orders)
        total_traded_val = Decimal("0.00")
        total_fees = Decimal("0.00")

        for o in filled_orders:
            p = o.ledger_entry.price if (o.ledger_entry and o.ledger_entry.price is not None) else Decimal("0.00")
            total_traded_val += Decimal(str(o.quantity)) * p
            total_fees += o.fee

        total_traded_val = total_traded_val.quantize(PAISA, ROUND_HALF_UP)
        total_fees = total_fees.quantize(PAISA, ROUND_HALF_UP)

        avg_equity = (
            sum(pt.equity for pt in window_curve) / Decimal(str(num_curve_days))
            if num_curve_days > 0
            else portfolio.starting_cash
        )
        turnover_val = (
            (total_traded_val / avg_equity).quantize(FOUR_DECIMALS, ROUND_HALF_UP)
            if avg_equity > 0
            else Decimal("0.0000")
        )
        fee_drag = (
            ((total_fees / portfolio.starting_cash) * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
            if portfolio.starting_cash > 0
            else Decimal("0.00")
        )

        vo_trades = ValueObject(
            value=Decimal(str(trade_count)),
            unit="COUNT",
            source_name="Order Execution Log",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_traded_val = ValueObject(
            value=total_traded_val,
            unit="CURRENCY",
            source_name="Filled Orders Aggregation",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_turnover = ValueObject(
            value=turnover_val,
            unit="RATIO",
            source_name="Total Traded Value / Average Equity",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_fees = ValueObject(
            value=total_fees,
            unit="CURRENCY",
            source_name="Execution Fee Accounting",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_fee_drag = ValueObject(
            value=fee_drag,
            unit="PERCENT",
            source_name="Total Fees / Starting Capital",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )

        register_val("Total Traded Count", vo_trades)
        register_val("Total Traded Value", vo_traded_val)
        register_val("Portfolio Turnover Ratio", vo_turnover)
        register_val("Total Simulation Fees", vo_fees)
        register_val("Fee Drag on Capital", vo_fee_drag)

        trading_activity = TradingActivityMetrics(
            trade_count=vo_trades,
            total_traded_value=vo_traded_val,
            turnover=vo_turnover,
            total_fees=vo_fees,
            fee_drag_pct=vo_fee_drag,
        )

        # -------------------------------------------------------------------
        # 5. Holding Periods (FIFO Lot Matching)
        # -------------------------------------------------------------------
        # FIFO queue per symbol: list of {"buy_date": date, "qty": int, "price": Decimal}
        buy_queues: dict[str, list[dict[str, Any]]] = defaultdict(list)
        closed_lot_durations: list[int] = []

        for o in all_historical_orders:
            o_date = datetime.strptime(o.quote_date[:10], "%Y-%m-%d").date()
            sym = o.symbol
            if o.side == "BUY":
                buy_price = o.ledger_entry.price if (o.ledger_entry and o.ledger_entry.price is not None) else Decimal("0.00")
                buy_queues[sym].append({
                    "buy_date": o_date,
                    "qty": o.quantity,
                    "price": buy_price,
                })
            elif o.side == "SELL":
                qty_to_match = o.quantity
                while qty_to_match > 0 and buy_queues[sym]:
                    oldest_lot = buy_queues[sym][0]
                    matched_qty = min(qty_to_match, oldest_lot["qty"])
                    duration_days = (o_date - oldest_lot["buy_date"]).days
                    # Only record in closed_lot_durations if sell occurred within evaluation window
                    if start_date <= o_date <= end_date:
                        closed_lot_durations.append(max(0, duration_days))

                    oldest_lot["qty"] -= matched_qty
                    qty_to_match -= matched_qty
                    if oldest_lot["qty"] == 0:
                        buy_queues[sym].pop(0)

        # Build open lots inventory as of end_date
        open_lots_list: list[OpenLotItem] = []
        for sym, queue in buy_queues.items():
            for lot in queue:
                if lot["qty"] > 0:
                    age = (end_date - lot["buy_date"]).days
                    open_lots_list.append(
                        OpenLotItem(
                            symbol=sym,
                            buy_date=str(lot["buy_date"]),
                            quantity=lot["qty"],
                            buy_price=lot["price"],
                            age_days=max(0, age),
                        )
                    )

        if closed_lot_durations:
            avg_holding = (
                Decimal(str(sum(closed_lot_durations) / len(closed_lot_durations)))
            ).quantize(PAISA, ROUND_HALF_UP)
            med_holding = (
                Decimal(str(statistics.median(closed_lot_durations)))
            ).quantize(PAISA, ROUND_HALF_UP)
            vo_avg_hold = ValueObject(
                value=avg_holding,
                unit="DAYS",
                source_name="FIFO Lot Matching",
                provenance_class=ProvenanceClass.DERIVED,
                as_of=as_of_now,
            )
            vo_med_hold = ValueObject(
                value=med_holding,
                unit="DAYS",
                source_name="FIFO Lot Matching",
                provenance_class=ProvenanceClass.DERIVED,
                as_of=as_of_now,
            )
        else:
            vo_avg_hold = ValueObject(
                value=None,
                unit="DAYS",
                source_name="FIFO Lot Matching",
                provenance_class=ProvenanceClass.DERIVED,
                reason="No closed positions liquidated in this period",
                quality_flags=[QualityFlag.MISSING],
                as_of=as_of_now,
            )
            vo_med_hold = ValueObject(
                value=None,
                unit="DAYS",
                source_name="FIFO Lot Matching",
                provenance_class=ProvenanceClass.DERIVED,
                reason="No closed positions liquidated in this period",
                quality_flags=[QualityFlag.MISSING],
                as_of=as_of_now,
            )

        register_val("Average Holding Period (Closed)", vo_avg_hold)
        register_val("Median Holding Period (Closed)", vo_med_hold)

        holding_periods = HoldingPeriodMetrics(
            avg_holding_days_closed=vo_avg_hold,
            median_holding_days_closed=vo_med_hold,
            closed_lot_count=len(closed_lot_durations),
            open_lots=open_lots_list,
        )

        # -------------------------------------------------------------------
        # 6. Outcome Statistics
        # -------------------------------------------------------------------
        # Calculate realized P/L across sell executions in window
        # Profit per sale = (sell_price - avg_cost_at_sale) * qty - fee
        # Let's inspect sell executions in window
        sell_orders_in_window = [o for o in filled_orders if o.side == "SELL"]
        closed_trades_count = len(sell_orders_in_window)

        # Track historical running cost basis to compute exact gain/loss on each sale
        running_qty: dict[str, int] = defaultdict(int)
        running_cost: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        sale_pnls: list[Decimal] = []
        realized_pnl_total = Decimal("0.00")
        stock_total_realized: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))

        for o in all_historical_orders:
            o_date = datetime.strptime(o.quote_date[:10], "%Y-%m-%d").date()
            sym = o.symbol
            p = o.ledger_entry.price if (o.ledger_entry and o.ledger_entry.price is not None) else Decimal("0.00")
            q = o.quantity
            fee = o.fee

            if o.side == "BUY":
                running_qty[sym] += q
                running_cost[sym] += (Decimal(str(q)) * p + fee)
            elif o.side == "SELL":
                cur_q = running_qty[sym]
                cur_cost = running_cost[sym]
                avg_c = (cur_cost / Decimal(str(cur_q))) if cur_q > 0 else Decimal("0.00")
                cost_of_sold = (avg_c * Decimal(str(q))).quantize(PAISA, ROUND_HALF_UP)
                gross_proceeds = Decimal(str(q)) * p
                net_sale_pnl = gross_proceeds - cost_of_sold - fee

                running_qty[sym] -= q
                running_cost[sym] -= cost_of_sold

                if start_date <= o_date <= end_date:
                    sale_pnls.append(net_sale_pnl)
                    realized_pnl_total += net_sale_pnl
                    stock_total_realized[sym] += net_sale_pnl

        realized_pnl_total = realized_pnl_total.quantize(PAISA, ROUND_HALF_UP)
        unrealized_pnl_total = sum((h.unrealized_pnl for h in analytics.holdings), Decimal("0.00")).quantize(PAISA, ROUND_HALF_UP)

        vo_realized = ValueObject(
            value=realized_pnl_total,
            unit="CURRENCY",
            source_name="Realized Sale P&L",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_unrealized = ValueObject(
            value=unrealized_pnl_total,
            unit="CURRENCY",
            source_name="Unrealized Holdings P&L",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        register_val("Total Realized Profit/Loss", vo_realized)
        register_val("Total Unrealized Profit/Loss", vo_unrealized)

        # Win Rate (needs >= 3 closed sales per minimum data rule)
        if closed_trades_count < 3:
            vo_win_rate = ValueObject(
                value=None,
                unit="PERCENT",
                source_name="Trade Outcome Evaluation",
                provenance_class=ProvenanceClass.DERIVED,
                reason=f"Requires at least 3 closed trades to compute win rate (observed: {closed_trades_count})",
                quality_flags=[QualityFlag.LOW_HISTORY],
                as_of=as_of_now,
            )
        else:
            wins = [pnl for pnl in sale_pnls if pnl > Decimal("0.00")]
            win_rate = ((Decimal(str(len(wins))) / Decimal(str(closed_trades_count))) * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
            vo_win_rate = ValueObject(
                value=win_rate,
                unit="PERCENT",
                source_name="Trade Outcome Evaluation",
                provenance_class=ProvenanceClass.DERIVED,
                as_of=as_of_now,
            )
        register_val("Trade Win Rate", vo_win_rate)

        # Average Win & Average Loss
        winning_trades = [pnl for pnl in sale_pnls if pnl > Decimal("0.00")]
        losing_trades = [pnl for pnl in sale_pnls if pnl < Decimal("0.00")]

        if winning_trades:
            avg_win_val = (sum(winning_trades) / Decimal(str(len(winning_trades)))).quantize(PAISA, ROUND_HALF_UP)
            vo_avg_win = ValueObject(
                value=avg_win_val,
                unit="CURRENCY",
                source_name="Winning Closed Trades",
                provenance_class=ProvenanceClass.DERIVED,
                as_of=as_of_now,
            )
        else:
            vo_avg_win = ValueObject(
                value=None,
                unit="CURRENCY",
                source_name="Winning Closed Trades",
                provenance_class=ProvenanceClass.DERIVED,
                reason="No winning closed trades in this period",
                quality_flags=[QualityFlag.MISSING],
                as_of=as_of_now,
            )

        if losing_trades:
            avg_loss_val = (sum(losing_trades) / Decimal(str(len(losing_trades)))).quantize(PAISA, ROUND_HALF_UP)
            vo_avg_loss = ValueObject(
                value=avg_loss_val,
                unit="CURRENCY",
                source_name="Losing Closed Trades",
                provenance_class=ProvenanceClass.DERIVED,
                as_of=as_of_now,
            )
        else:
            vo_avg_loss = ValueObject(
                value=None,
                unit="CURRENCY",
                source_name="Losing Closed Trades",
                provenance_class=ProvenanceClass.DERIVED,
                reason="No losing closed trades in this period",
                quality_flags=[QualityFlag.MISSING],
                as_of=as_of_now,
            )

        register_val("Average Winning Trade", vo_avg_win)
        register_val("Average Losing Trade", vo_avg_loss)

        # Largest single-stock contribution (realized + unrealized per symbol)
        stock_contributions: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for sym, r_pnl in stock_total_realized.items():
            stock_contributions[sym] += r_pnl
        for h in analytics.holdings:
            stock_contributions[h.symbol] += h.unrealized_pnl

        if stock_contributions:
            best_contrib_sym = max(stock_contributions.keys(), key=lambda s: stock_contributions[s])
            best_contrib_val = stock_contributions[best_contrib_sym].quantize(PAISA, ROUND_HALF_UP)
            vo_contrib = ValueObject(
                value=best_contrib_val,
                unit="CURRENCY",
                source_name=f"Aggregate Return Contribution ({best_contrib_sym})",
                provenance_class=ProvenanceClass.DERIVED,
                as_of=as_of_now,
            )
        else:
            best_contrib_sym = None
            vo_contrib = ValueObject(
                value=Decimal("0.00"),
                unit="CURRENCY",
                source_name="Return Contribution",
                provenance_class=ProvenanceClass.DERIVED,
                as_of=as_of_now,
            )
        register_val("Largest Single Stock Contribution", vo_contrib)

        outcomes = OutcomeStatistics(
            realized_pnl=vo_realized,
            unrealized_pnl=vo_unrealized,
            closed_trades_count=closed_trades_count,
            win_rate_pct=vo_win_rate,
            avg_win=vo_avg_win,
            avg_loss=vo_avg_loss,
            largest_single_stock_contribution=vo_contrib,
            contributing_symbol=best_contrib_sym,
        )

        # -------------------------------------------------------------------
        # 7. Drawdown Timing Dynamics
        # -------------------------------------------------------------------
        # Identify deepest trough and corresponding peak
        deepest_dd = Decimal("0.00")
        deepest_peak_date: str | None = None
        deepest_trough_date: str | None = None
        current_peak = Decimal("0.00")
        current_peak_date: str | None = None
        days_below_peak = 0

        for pt in window_curve:
            eq = pt.equity
            d_str = pt.date

            if eq >= current_peak:
                current_peak = eq
                current_peak_date = d_str
            else:
                days_below_peak += 1
                if current_peak > Decimal("0.00"):
                    cur_dd = ((current_peak - eq) / current_peak * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
                    if cur_dd > deepest_dd:
                        deepest_dd = cur_dd
                        deepest_peak_date = current_peak_date
                        deepest_trough_date = d_str

        recovered = False
        days_peak_to_trough = None
        if deepest_peak_date and deepest_trough_date:
            p_dt = datetime.strptime(deepest_peak_date, "%Y-%m-%d").date()
            t_dt = datetime.strptime(deepest_trough_date, "%Y-%m-%d").date()
            days_peak_to_trough = max(0, (t_dt - p_dt).days)
            # Check if equity reached deepest_peak by end of curve
            end_eq = window_curve[-1].equity
            # Lookup peak equity value
            peak_val = next((pt.equity for pt in window_curve if pt.date == deepest_peak_date), Decimal("0.00"))
            recovered = (end_eq >= peak_val)

        vo_max_dd = ValueObject(
            value=analytics.max_drawdown_pct,
            unit="PERCENT",
            source_name="Historical High-Water Mark",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        register_val("Maximum Drawdown Percentage", vo_max_dd)

        drawdown_timing = DrawdownTimingMetrics(
            peak_date=deepest_peak_date,
            trough_date=deepest_trough_date,
            days_peak_to_trough=days_peak_to_trough,
            recovered=recovered,
            days_below_peak=days_below_peak,
            max_drawdown_pct=vo_max_dd,
        )

        # -------------------------------------------------------------------
        # 8. Best and Worst Single Day
        # -------------------------------------------------------------------
        daily_returns = [
            (pt.date, pt.daily_return_pct)
            for pt in window_curve
            if pt.daily_return_pct is not None
        ]

        if daily_returns:
            best_pt = max(daily_returns, key=lambda x: x[1])
            worst_pt = min(daily_returns, key=lambda x: x[1])
            vo_best = ValueObject(
                value=best_pt[1],
                unit="PERCENT",
                source_name=f"Daily Equity Return ({best_pt[0]})",
                provenance_class=ProvenanceClass.DERIVED,
                as_of=as_of_now,
            )
            vo_worst = ValueObject(
                value=worst_pt[1],
                unit="PERCENT",
                source_name=f"Daily Equity Return ({worst_pt[0]})",
                provenance_class=ProvenanceClass.DERIVED,
                as_of=as_of_now,
            )
            best_day_date = best_pt[0]
            worst_day_date = worst_pt[0]
        else:
            vo_best = ValueObject(
                value=None,
                unit="PERCENT",
                source_name="Daily Equity Return",
                provenance_class=ProvenanceClass.DERIVED,
                reason="Fewer than 2 daily equity points available to compute daily returns",
                quality_flags=[QualityFlag.LOW_HISTORY],
                as_of=as_of_now,
            )
            vo_worst = ValueObject(
                value=None,
                unit="PERCENT",
                source_name="Daily Equity Return",
                provenance_class=ProvenanceClass.DERIVED,
                reason="Fewer than 2 daily equity points available to compute daily returns",
                quality_flags=[QualityFlag.LOW_HISTORY],
                as_of=as_of_now,
            )
            best_day_date = None
            worst_day_date = None

        register_val("Best Single Day Return", vo_best)
        register_val("Worst Single Day Return", vo_worst)

        day_extremes = DayExtremesMetrics(
            best_day_date=best_day_date,
            best_day_return_pct=vo_best,
            worst_day_date=worst_day_date,
            worst_day_return_pct=vo_worst,
        )

        # -------------------------------------------------------------------
        # 9. Benchmark Comparison (Nifty 50)
        # -------------------------------------------------------------------
        # Look for Nifty 50 index instrument in database
        bench_inst = session.scalar(
            select(Instrument).where(
                func.upper(Instrument.symbol).in_(["NIFTY50", "NIFTY 50", "^NSEI", "NIFTY"])
            )
        )

        bench_return_pct = None
        excess_return_pct = None
        bench_status = "UNAVAILABLE"
        bench_reason = "Benchmark price bars for Nifty 50 are not available for the requested period (never estimated)"

        if bench_inst:
            # Query price bars on start_date and end_date
            bar_start = DatedQuoteService.get_dated_quote(session, bench_inst.symbol, from_iso)
            bar_end = DatedQuoteService.get_dated_quote(session, bench_inst.symbol, to_iso)

            if bar_start.is_valid and bar_end.is_valid and bar_start.price and bar_end.price and bar_start.price > 0:
                p_start = bar_start.price
                p_end = bar_end.price
                bench_ret = (((p_end - p_start) / p_start) * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
                excess_ret = (analytics.total_return_pct - bench_ret).quantize(PAISA, ROUND_HALF_UP)
                bench_return_pct = bench_ret
                excess_return_pct = excess_ret
                bench_status = "AVAILABLE"
                bench_reason = None

        vo_port_ret = ValueObject(
            value=analytics.total_return_pct,
            unit="PERCENT",
            source_name="Portfolio Equity Return",
            provenance_class=ProvenanceClass.DERIVED,
            as_of=as_of_now,
        )
        vo_bench_ret = ValueObject(
            value=bench_return_pct,
            unit="PERCENT",
            source_name="Nifty 50 Index Return",
            provenance_class=ProvenanceClass.DERIVED,
            reason=bench_reason,
            quality_flags=[QualityFlag.MISSING] if bench_status == "UNAVAILABLE" else [],
            as_of=as_of_now,
        )
        vo_excess_ret = ValueObject(
            value=excess_return_pct,
            unit="PERCENT",
            source_name="Portfolio Return - Benchmark Return",
            provenance_class=ProvenanceClass.DERIVED,
            reason=bench_reason,
            quality_flags=[QualityFlag.MISSING] if bench_status == "UNAVAILABLE" else [],
            as_of=as_of_now,
        )

        register_val("Portfolio Window Return", vo_port_ret)
        register_val("Nifty 50 Benchmark Return", vo_bench_ret)
        register_val("Excess Alpha Return", vo_excess_ret)

        benchmark = BenchmarkComparison(
            benchmark_symbol="NIFTY 50",
            portfolio_return_pct=vo_port_ret,
            benchmark_return_pct=vo_bench_ret,
            excess_return_pct=vo_excess_ret,
            status=bench_status,
            reason=bench_reason,
        )

        return BehaviourAnalyticsResponse(
            portfolio_id=portfolio.portfolio_id,
            period_from=from_iso,
            period_to=to_iso,
            base_currency=portfolio.base_currency,
            concentration=concentration,
            trading_activity=trading_activity,
            holding_periods=holding_periods,
            outcomes=outcomes,
            drawdown_timing=drawdown_timing,
            day_extremes=day_extremes,
            benchmark=benchmark,
            citations=citations,
            warnings=analytics.warnings,
        )

    @classmethod
    def build_session_pack(
        cls,
        session: Session,
        portfolio_id: str,
        from_date_str: str | None = None,
        to_date_str: str | None = None,
        tier: str = "BEGINNER",
        include_private_notes: bool = False,
    ) -> SessionFactPack:
        """Constructs a compact JSON-serializable session fact pack under 2,500 tokens with zero PII."""
        portfolio = session.scalar(
            select(Portfolio).where(Portfolio.portfolio_id == portfolio_id)
        )
        if not portfolio:
            raise ValueError(f"Portfolio '{portfolio_id}' not found")

        settings = get_settings()

        # 1. Compute behaviour response
        behaviour = cls.get_behaviour_analytics(
            session=session,
            portfolio_id=portfolio_id,
            from_date_str=from_date_str,
            to_date_str=to_date_str,
        )

        # 2. Get headline analytics from M4.3
        analytics = PortfolioAnalyticsService.get_analytics(
            session=session,
            portfolio_id=portfolio_id,
            as_of_date_str=behaviour.period_to,
        )

        # 3. Privacy: hash the owner id (SHA-256); never the raw id
        hashed_uid = hashlib.sha256(
            (portfolio.owner_user_id or portfolio.portfolio_id).encode("utf-8")
        ).hexdigest()

        # 4. Top 5 largest trades by monetary value
        filled_orders = session.scalars(
            select(Order)
            .options(joinedload(Order.ledger_entry))
            .where(
                Order.portfolio_id == portfolio_id,
                Order.status == "FILLED",
                func.substr(Order.quote_date, 1, 10) >= behaviour.period_from,
                func.substr(Order.quote_date, 1, 10) <= behaviour.period_to,
            )
        ).all()

        trades_list: list[TradeFactItem] = []
        for o in filled_orders:
            p = o.ledger_entry.price if (o.ledger_entry and o.ledger_entry.price is not None) else Decimal("0.00")
            t_val = (Decimal(str(o.quantity)) * p).quantize(PAISA, ROUND_HALF_UP)
            trades_list.append(
                TradeFactItem(
                    order_id=o.order_id,
                    symbol=o.symbol,
                    side=o.side.value if hasattr(o.side, "value") else str(o.side),
                    quantity=o.quantity,
                    price=p,
                    fee=o.fee,
                    trade_date=o.quote_date[:10],
                    total_value=t_val,
                )
            )
        sorted_trades = sorted(trades_list, key=lambda t: t.total_value, reverse=True)[:5]

        # 5. Top 3 largest positions at period close
        positions_list: list[PositionFactItem] = []
        for h in analytics.holdings:
            positions_list.append(
                PositionFactItem(
                    symbol=h.symbol,
                    quantity=h.quantity,
                    avg_cost=h.avg_cost,
                    last_price=h.last_price,
                    market_value=h.market_value,
                    weight_pct=h.allocation_pct,
                )
            )
        sorted_positions = sorted(positions_list, key=lambda p: p.market_value, reverse=True)[:3]

        # 6. Load allowed glossary terms from config/glossary_terms.yaml
        glossary_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
            "config",
            "glossary_terms.yaml",
        )
        allowed_terms: list[str] = []
        if os.path.exists(glossary_path):
            try:
                with open(glossary_path, "r", encoding="utf-8") as f:
                    g_cfg = yaml.safe_load(f)
                    allowed_terms = [t["id"] for t in g_cfg.get("terms", [])]
            except Exception:
                pass

        if not allowed_terms:
            allowed_terms = [
                "diversification", "concentration-risk", "volatility", "drawdown",
                "benchmark", "turnover", "transaction-costs", "holding-period",
                "realized-and-unrealized-profit", "position-sizing", "cash-allocation",
                "return", "risk", "rebalancing", "market-capitalization",
            ]

        # 7. Document data gaps
        data_gaps: list[str] = []
        if behaviour.benchmark.status == "UNAVAILABLE":
            data_gaps.append("Benchmark Nifty 50 price bars unavailable")
        if behaviour.outcomes.win_rate_pct.value is None:
            data_gaps.append(behaviour.outcomes.win_rate_pct.reason or "Win rate unavailable")
        if analytics.annualized_volatility.status == "UNAVAILABLE":
            data_gaps.append(analytics.annualized_volatility.reason or "Volatility unavailable")
        data_gaps.extend(analytics.warnings)

        # 8. M4.9 Decision Snapshots
        from app.schemas.portfolio_behaviour import DecisionFactItem
        from app.services.m4_portfolio.order_service import OrderExecutionEngine

        raw_snapshots = OrderExecutionEngine.get_decision_snapshots(session, portfolio_id)
        decision_items: list[DecisionFactItem] = []
        for s in raw_snapshots:
            note = None
            if include_private_notes and s.private_note:
                note = sanitize_note_pii(s.private_note)

            decision_items.append(
                DecisionFactItem(
                    order_id=s.order_id,
                    symbol=s.symbol,
                    side=s.side.value if hasattr(s.side, "value") else str(s.side),
                    quantity=s.quantity,
                    price=s.price_at_order,
                    trade_date=s.as_of_date,
                    reasons=s.reasons or [],
                    planned_holding_period=s.planned_holding_period,
                    private_note=note,
                    weight_before_pct=s.weight_before_pct,
                    weight_after_pct=s.weight_after_pct,
                    preview_metrics=s.preview_metrics or {},
                )
            )

        # 9. M4.8 Attribution & Baselines
        attribution_summary = None
        baseline_comparisons = None
        try:
            from app.services.m4_portfolio.attribution_service import PortfolioAttributionService
            attr_resp = PortfolioAttributionService.get_attribution(
                session=session,
                portfolio_id=portfolio_id,
                from_date_str=behaviour.period_from,
                to_date_str=behaviour.period_to,
                as_of_date_str=behaviour.period_to,
            )
            attribution_summary = {
                "holding_contributions": [
                    {
                        "symbol": c.symbol,
                        "weight_pct": float(c.avg_weight_pct.value or 0),
                        "total_return_pct": float(c.stock_return_pct.value or 0),
                        "contribution_pct": float(c.contribution_pct.value or 0),
                    }
                    for c in attr_resp.contributions
                ],
                "benchmark_decomposition": {
                    "portfolio_return_pct": float(
                        attr_resp.benchmark_decomposition.portfolio_return_pct.value or 0
                    ),
                    "benchmark_return_pct": (
                        float(attr_resp.benchmark_decomposition.benchmark_return_pct.value)
                        if attr_resp.benchmark_decomposition.benchmark_return_pct.value is not None
                        else None
                    ),
                    "total_difference_pct": (
                        float(attr_resp.benchmark_decomposition.total_difference_pct.value)
                        if attr_resp.benchmark_decomposition.total_difference_pct.value is not None
                        else None
                    ),
                    "cash_impact_pct": float(attr_resp.benchmark_decomposition.cash_impact_pct.value or 0),
                    "fee_drag_pct": float(attr_resp.benchmark_decomposition.fee_drag_pct.value or 0),
                    "stock_selection_timing_pct": float(
                        attr_resp.benchmark_decomposition.stock_selection_timing_pct.value or 0
                    ),
                },
            }
            baseline_comparisons = {
                "nifty50_final_return_pct": (
                    float(attr_resp.baselines.nifty_return_pct.value)
                    if attr_resp.baselines.nifty_return_pct
                    and attr_resp.baselines.nifty_return_pct.value is not None
                    else None
                ),
                "first_buys_final_return_pct": (
                    float(attr_resp.baselines.first_buys_return_pct.value)
                    if attr_resp.baselines.first_buys_return_pct
                    and attr_resp.baselines.first_buys_return_pct.value is not None
                    else None
                ),
                "cash_only_final_return_pct": (
                    float(attr_resp.baselines.cash_return_pct.value)
                    if attr_resp.baselines.cash_return_pct
                    and attr_resp.baselines.cash_return_pct.value is not None
                    else 0.0
                ),
            }
        except Exception as e:
            logger.warning("Could not generate attribution summary for debrief fact pack: %s", e)

        # 10. Register Decision Snapshot Citations
        citations_pack = dict(behaviour.citations)
        c_idx = len(citations_pack) + 1
        for idx, snap in enumerate(decision_items[:5], 1):
            tag = f"v{c_idx}"
            c_idx += 1
            citations_pack[tag] = {
                "label": f"Decision #{idx} ({snap.symbol} {snap.side})",
                "value": float(snap.price),
                "unit": "CURRENCY",
                "trade_date": snap.trade_date,
                "reasons": snap.reasons,
            }

        # 11. Assembled pack v2
        return SessionFactPack(
            schema_version="2.0.0",
            hashed_user_id=hashed_uid,
            portfolio_id=portfolio.portfolio_id,
            tier=tier.upper(),
            period={"from": behaviour.period_from, "to": behaviour.period_to},
            settings={
                "starting_cash": float(portfolio.starting_cash),
                "base_currency": portfolio.base_currency,
                "fee_pct": float(getattr(settings, "SIMULATION_FEE_PCT", 0.001)),
                "fee_flat": float(getattr(settings, "SIMULATION_FEE_FLAT", 20.0)),
                "price_source": "NSE closing price bars via DatedQuoteService",
            },
            headline_analytics={
                "total_equity": float(analytics.total_equity),
                "total_return_amount": float(analytics.total_return_amount),
                "total_return_pct": float(analytics.total_return_pct),
                "max_drawdown_pct": float(analytics.max_drawdown_pct),
                "annualized_volatility": (
                    float(analytics.annualized_volatility.value)
                    if analytics.annualized_volatility.value is not None
                    else None
                ),
            },
            behaviour_metrics={
                "max_single_position_weight": float(behaviour.concentration.max_single_position_weight.value or 0),
                "top_1_weight": float(behaviour.concentration.top_1_weight.value or 0),
                "top_3_weight": float(behaviour.concentration.top_3_weight.value or 0),
                "herfindahl_index": float(behaviour.concentration.herfindahl_index.value or 0),
                "days_above_50pct": int(behaviour.concentration.days_above_50pct_single_stock.value or 0),
                "cash_drag_pct": float(behaviour.concentration.cash_drag_pct.value or 0),
                "trade_count": int(behaviour.trading_activity.trade_count.value or 0),
                "total_traded_value": float(behaviour.trading_activity.total_traded_value.value or 0),
                "turnover": float(behaviour.trading_activity.turnover.value or 0),
                "total_fees": float(behaviour.trading_activity.total_fees.value or 0),
                "fee_drag_pct": float(behaviour.trading_activity.fee_drag_pct.value or 0),
                "avg_holding_days": (
                    float(behaviour.holding_periods.avg_holding_days_closed.value)
                    if behaviour.holding_periods.avg_holding_days_closed.value is not None
                    else None
                ),
                "realized_pnl": float(behaviour.outcomes.realized_pnl.value or 0),
                "unrealized_pnl": float(behaviour.outcomes.unrealized_pnl.value or 0),
                "win_rate_pct": (
                    float(behaviour.outcomes.win_rate_pct.value)
                    if behaviour.outcomes.win_rate_pct.value is not None
                    else None
                ),
                "best_day_return_pct": (
                    float(behaviour.day_extremes.best_day_return_pct.value)
                    if behaviour.day_extremes.best_day_return_pct.value is not None
                    else None
                ),
                "worst_day_return_pct": (
                    float(behaviour.day_extremes.worst_day_return_pct.value)
                    if behaviour.day_extremes.worst_day_return_pct.value is not None
                    else None
                ),
                "benchmark_excess_return_pct": (
                    float(behaviour.benchmark.excess_return_pct.value)
                    if behaviour.benchmark.excess_return_pct.value is not None
                    else None
                ),
            },
            attribution_summary=attribution_summary,
            baseline_comparisons=baseline_comparisons,
            decision_snapshots=decision_items,
            notes_included=include_private_notes,
            largest_trades=sorted_trades,
            largest_positions=sorted_positions,
            data_gaps=data_gaps,
            allowed_glossary_terms=allowed_terms,
            citations=citations_pack,
        )

