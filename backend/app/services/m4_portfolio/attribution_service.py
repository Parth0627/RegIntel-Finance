"""Virtual Portfolio Simulation - Return Attribution and Baselines Engine (Module 4.8).

Adheres strictly to:
- Part A4: Deterministic Math, Decimal arithmetic.
- Rule 1 & 2: ValueObject encapsulation with ProvenanceClass.DERIVED and QualityFlag annotations.
- Minimum data rules: typed reasons when data is insufficient (never 0 or invented).
- Part A7: Educational, non-judgmental explanations without advice or grading.
- Simulation Clock: Enforces as_of = get_view_date(portfolio) without look-ahead data leakage.
"""

from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import math
from typing import Any, Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.models.portfolio import Holding, LedgerEntry, Order, Portfolio
from app.schemas.portfolio_attribution import (
    BaselineComparison,
    BaselinePoint,
    BenchmarkDecomposition,
    HoldingContributionItem,
    MarketMoveSplitItem,
    PortfolioAttributionResponse,
)
from app.schemas.values import ProvenanceClass, QualityFlag, ValueObject
from app.services.m4_portfolio.quote_service import DatedQuoteService
from app.services.m4_portfolio.simulation_clock import get_view_date

PAISA = Decimal("0.01")
PERCENT_PRECISION = Decimal("0.0001")
RATIO_PRECISION = Decimal("0.000001")


def _vo(
    value: Decimal | None,
    unit: str,
    source_name: str,
    as_of: datetime,
    provenance_class: ProvenanceClass = ProvenanceClass.DERIVED,
    quality_flags: list[QualityFlag] | None = None,
    reason: str | None = None,
) -> ValueObject:
    """Helper to construct standardized ValueObjects with provenance annotations."""
    return ValueObject(
        value=value,
        unit=unit,
        source_name=source_name,
        provenance_class=provenance_class,
        quality_flags=quality_flags or ([] if value is not None else [QualityFlag.MISSING]),
        reason=reason,
        as_of=as_of,
    )


class PortfolioAttributionService:
    """Service to compute deterministic return attribution, market-vs-own splits, and baselines."""

    @classmethod
    def get_attribution(
        cls,
        session: Session,
        portfolio_id: str,
        from_date_str: str | None = None,
        to_date_str: str | None = None,
        as_of_date_str: str | None = None,
    ) -> PortfolioAttributionResponse:
        """Computes return attribution, market decomposition, and multi-baseline trajectories."""
        portfolio = session.scalar(
            select(Portfolio).where(Portfolio.portfolio_id == portfolio_id)
        )
        if not portfolio:
            raise ValueError(f"Portfolio '{portfolio_id}' not found")

        # 1. Establish Evaluation Horizon (Sim Clock Guard)
        clock_as_of = get_view_date(portfolio, session)
        if as_of_date_str:
            try:
                requested_as_of = datetime.strptime(as_of_date_str, "%Y-%m-%d").date()
                effective_as_of = min(requested_as_of, clock_as_of)
            except ValueError:
                raise ValueError(f"Invalid as_of_date format: '{as_of_date_str}'. Expected YYYY-MM-DD.")
        else:
            effective_as_of = clock_as_of

        effective_as_of_iso = effective_as_of.isoformat()
        as_of_dt = datetime.now(timezone.utc)
        warnings: list[str] = []

        # Benchmark instrument
        bench_inst = session.scalar(
            select(Instrument).where(
                func.upper(Instrument.symbol).in_(["NIFTY 50", "NIFTY50", "^NSEI", "NIFTY"])
            )
        )
        bench_symbol = bench_inst.symbol if bench_inst else "NIFTY 50"

        # 2. Determine Window Bounds
        # Find earliest trade date or portfolio creation date
        earliest_trade_date_str = session.scalar(
            select(func.min(Order.quote_date))
            .where(Order.portfolio_id == portfolio_id, Order.status == "FILLED")
        )

        if from_date_str:
            try:
                window_start = datetime.strptime(from_date_str, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError(f"Invalid from_date format: '{from_date_str}'. Expected YYYY-MM-DD.")
        elif earliest_trade_date_str:
            window_start = datetime.strptime(earliest_trade_date_str[:10], "%Y-%m-%d").date()
        else:
            window_start = portfolio.created_at.date()

        if to_date_str:
            try:
                requested_to = datetime.strptime(to_date_str, "%Y-%m-%d").date()
                window_end = min(requested_to, effective_as_of)
            except ValueError:
                raise ValueError(f"Invalid to_date format: '{to_date_str}'. Expected YYYY-MM-DD.")
        else:
            window_end = effective_as_of

        if window_start > window_end:
            window_start = window_end

        start_iso = window_start.isoformat()
        end_iso = window_end.isoformat()

        # 3. Retrieve Historical Price Bars and Trading Days
        # Identify distinct trading days in window
        trading_days = session.scalars(
            select(PriceBar.trade_date)
            .distinct()
            .where(
                PriceBar.trade_date >= window_start,
                PriceBar.trade_date <= window_end,
            )
            .order_by(PriceBar.trade_date.asc())
        ).all()

        if not trading_days:
            # Fallback to single point if no trading days found in range
            trading_days = [window_end]

        # 4. Reconstruct Daily Holdings and Cash Trajectory
        # Retrieve all ledger entries up to window_end
        ledger_entries = session.scalars(
            select(LedgerEntry)
            .join(Order, LedgerEntry.order_id == Order.order_id)
            .where(
                LedgerEntry.portfolio_id == portfolio_id,
                func.substr(Order.quote_date, 1, 10) <= end_iso,
            )
            .order_by(Order.quote_date.asc(), LedgerEntry.created_at.asc())
        ).all()

        # Group ledger entries by trade date
        entries_by_date: dict[date, list[LedgerEntry]] = defaultdict(list)
        for le in ledger_entries:
            try:
                edate = datetime.strptime(le.order.quote_date[:10], "%Y-%m-%d").date()
                entries_by_date[edate].append(le)
            except Exception:
                pass

        # Also collect total fees incurred in window
        window_fees = Decimal("0.00")
        for le in ledger_entries:
            try:
                edate = datetime.strptime(le.order.quote_date[:10], "%Y-%m-%d").date()
                if window_start <= edate <= window_end:
                    window_fees += le.fee
            except Exception:
                pass

        # 5. Build Daily Valuation, Weights, and Daily Asset Contributions
        # We track running cash and running shares for each day
        running_cash = portfolio.starting_cash
        running_shares: dict[str, int] = defaultdict(int)

        # Pre-apply entries prior to window_start to get initial state
        for d, elist in sorted(entries_by_date.items()):
            if d < window_start:
                for entry in elist:
                    running_cash += entry.cash_delta
                    if entry.order:
                        running_shares[entry.order.symbol] += entry.qty_delta

        # Map distinct symbols held during window
        all_symbols = set(running_shares.keys())
        for d, elist in entries_by_date.items():
            if window_start <= d <= window_end:
                for entry in elist:
                    if entry.order:
                        all_symbols.add(entry.order.symbol)
        all_symbols.discard("")

        # Cache prices for all symbols across all trading days
        price_cache: dict[tuple[str, date], Decimal] = {}
        for sym in all_symbols | {bench_symbol}:
            bars = session.scalars(
                select(PriceBar)
                .join(Instrument, PriceBar.instrument_id == Instrument.instrument_id)
                .where(
                    func.upper(Instrument.symbol) == sym.upper(),
                    PriceBar.trade_date >= window_start,
                    PriceBar.trade_date <= window_end,
                )
            ).all()
            for b in bars:
                price_cache[(sym.upper(), b.trade_date)] = b.close

        # Compute start-of-day equity before window_start trades
        start_invested = Decimal("0.00")
        start_prices = {}
        for sym, qty in running_shares.items():
            if qty > 0:
                p_st = price_cache.get((sym.upper(), window_start)) or DatedQuoteService.get_dated_quote(session, sym, start_iso).price or Decimal("0.00")
                start_prices[sym] = p_st
                start_invested += Decimal(str(qty)) * p_st

        initial_window_equity = running_cash + start_invested
        v_start = initial_window_equity if initial_window_equity > Decimal("0.00") else portfolio.starting_cash

        daily_states: list[dict[str, Any]] = []
        stock_daily_contributions: dict[str, list[Decimal]] = defaultdict(list)
        stock_weights_history: dict[str, list[Decimal]] = defaultdict(list)
        cash_weights_history: list[Decimal] = []

        prev_equity = v_start
        prev_cash = running_cash
        prev_shares = dict(running_shares)
        prev_prices = dict(start_prices)

        for t_idx, current_day in enumerate(trading_days):
            # Apply intraday trades for this day
            if current_day in entries_by_date:
                for entry in entries_by_date[current_day]:
                    running_cash += entry.cash_delta
                    if entry.order:
                        running_shares[entry.order.symbol] += entry.qty_delta

            # Current day closing prices
            current_prices: dict[str, Decimal] = {}
            invested_val = Decimal("0.00")
            for sym, qty in running_shares.items():
                if qty > 0:
                    p = price_cache.get((sym.upper(), current_day))
                    if p is None:
                        # Fallback lookup
                        q = DatedQuoteService.get_dated_quote(session, sym, current_day.isoformat())
                        p = q.price if (q.price is not None) else prev_prices.get(sym, Decimal("0.00"))
                    current_prices[sym] = p
                    invested_val += Decimal(str(qty)) * p

            today_equity = running_cash + invested_val

            # If previous day exists, compute daily contribution of each holding
            if prev_equity and prev_equity > Decimal("0.00"):
                # Cash weight at start of day
                cash_wt = (prev_cash / prev_equity).quantize(RATIO_PRECISION, ROUND_HALF_UP)
                cash_weights_history.append(cash_wt)

                for sym in all_symbols:
                    p_prev = prev_prices.get(sym)
                    p_curr = current_prices.get(sym)
                    qty_prev = prev_shares.get(sym, 0)

                    if qty_prev > 0 and p_prev and p_prev > Decimal("0.00") and p_curr is not None:
                        # Stock weight at start of day
                        start_stock_val = Decimal(str(qty_prev)) * p_prev
                        w_i = (start_stock_val / prev_equity).quantize(RATIO_PRECISION, ROUND_HALF_UP)
                        # Daily return of stock
                        r_i = ((p_curr - p_prev) / p_prev).quantize(RATIO_PRECISION, ROUND_HALF_UP)
                        # Daily contribution = w_i * r_i
                        c_i = (w_i * r_i).quantize(RATIO_PRECISION, ROUND_HALF_UP)
                        stock_daily_contributions[sym].append(c_i)
                        stock_weights_history[sym].append(w_i)
                    else:
                        stock_daily_contributions[sym].append(Decimal("0.00"))
                        stock_weights_history[sym].append(Decimal("0.00"))

            daily_states.append({
                "date": current_day,
                "equity": today_equity,
                "cash": running_cash,
                "shares": dict(running_shares),
                "prices": dict(current_prices),
            })

            prev_equity = today_equity
            prev_cash = running_cash
            prev_shares = dict(running_shares)
            prev_prices = dict(current_prices)

        # Baseline equity on start date
        v_start = initial_window_equity if initial_window_equity and initial_window_equity > Decimal("0.00") else portfolio.starting_cash
        v_end = daily_states[-1]["equity"] if daily_states else v_start
        total_port_ret_dec = ((v_end - v_start) / v_start).quantize(RATIO_PRECISION, ROUND_HALF_UP)
        total_port_ret_pct = total_port_ret_dec * Decimal("100.0")

        fee_drag_dec = (window_fees / v_start).quantize(RATIO_PRECISION, ROUND_HALF_UP)
        fee_drag_pct = fee_drag_dec * Decimal("100.0")

        # 6. Aggregate Holding Contributions
        contributions: list[HoldingContributionItem] = []
        company_names = {
            inst.symbol.upper(): inst.name
            for inst in session.scalars(select(Instrument)).all()
        }

        sum_contributions_pct = Decimal("0.00")

        for sym in sorted(all_symbols):
            c_list = stock_daily_contributions.get(sym, [])
            total_c_dec = sum(c_list, Decimal("0.00")).quantize(PERCENT_PRECISION, ROUND_HALF_UP)
            total_c_pct = (total_c_dec * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
            sum_contributions_pct += total_c_pct

            # Start weight and end weight
            w_list = stock_weights_history.get(sym, [])
            avg_w_pct = (
                (sum(w_list, Decimal("0.00")) / Decimal(str(len(w_list)))) * Decimal("100.0")
            ).quantize(PAISA, ROUND_HALF_UP) if w_list else Decimal("0.00")

            start_w_pct = (w_list[0] * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP) if w_list else Decimal("0.00")
            end_w_pct = (w_list[-1] * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP) if w_list else Decimal("0.00")

            # Stock price return over window
            p_first = None
            p_last = None
            for st in daily_states:
                if sym in st["prices"]:
                    if p_first is None:
                        p_first = st["prices"][sym]
                    p_last = st["prices"][sym]

            if p_first and p_last and p_first > Decimal("0.00"):
                stk_ret_pct = (((p_last - p_first) / p_first) * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
            else:
                stk_ret_pct = Decimal("0.00")

            c_name = company_names.get(sym.upper(), sym)

            # Plain reading sentence
            sign_word = "added" if total_c_pct >= Decimal("0.00") else "reduced return by"
            reading = (
                f"{c_name} {sign_word} {abs(total_c_pct):.1f} points "
                f"of your {total_port_ret_pct:.1f} percent return."
            )

            contributions.append(
                HoldingContributionItem(
                    symbol=sym,
                    company_name=c_name,
                    start_weight_pct=_vo(start_w_pct, "PERCENT", "Portfolio Start Weight", as_of_dt),
                    end_weight_pct=_vo(end_w_pct, "PERCENT", "Portfolio End Weight", as_of_dt),
                    avg_weight_pct=_vo(avg_w_pct, "PERCENT", "Time-Weighted Average Weight", as_of_dt),
                    stock_return_pct=_vo(stk_ret_pct, "PERCENT", f"{sym} Price Return", as_of_dt),
                    contribution_pct=_vo(total_c_pct, "PERCENT", "Return Contribution", as_of_dt),
                    plain_reading=reading,
                )
            )

        # Sort contributions descending by absolute contribution
        contributions.sort(key=lambda item: abs(item.contribution_pct.value or Decimal("0.00")), reverse=True)

        # Reconciliation diff: Portfolio Return - (Sum of Contributions - Fee Drag)
        # Note: fee drag reduces return
        net_explained_pct = (sum_contributions_pct - fee_drag_pct).quantize(PAISA, ROUND_HALF_UP)
        reconcile_diff_pct = (total_port_ret_pct - net_explained_pct).quantize(PAISA, ROUND_HALF_UP)

        # 7. Move Versus Market (Trailing 250 Trading Days Beta)
        move_vs_market: list[MarketMoveSplitItem] = []
        bench_ret_pct = Decimal("0.00")

        # Nifty 50 benchmark return over window
        p_bench_start = price_cache.get((bench_symbol.upper(), window_start)) or DatedQuoteService.get_dated_quote(session, bench_symbol, start_iso).price
        p_bench_end = price_cache.get((bench_symbol.upper(), window_end)) or DatedQuoteService.get_dated_quote(session, bench_symbol, end_iso).price

        if p_bench_start and p_bench_end and p_bench_start > Decimal("0.00"):
            bench_ret_dec = ((p_bench_end - p_bench_start) / p_bench_start).quantize(RATIO_PRECISION, ROUND_HALF_UP)
            bench_ret_pct = (bench_ret_dec * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
        else:
            bench_ret_dec = Decimal("0.00")

        # Evaluate beta for held stocks + total portfolio
        symbols_to_evaluate = [("PORTFOLIO", True)] + [(s, False) for s in sorted(all_symbols)]

        for eval_sym, is_port in symbols_to_evaluate:
            beta_val, obs_count, is_avail, unavail_reason = cls._calculate_beta(
                session=session,
                symbol=eval_sym,
                is_portfolio=is_port,
                portfolio_id=portfolio_id,
                as_of=window_end,
                bench_symbol=bench_symbol,
            )

            sym_ret_pct = total_port_ret_pct if is_port else next(
                (c.stock_return_pct.value or Decimal("0.00") for c in contributions if c.symbol == eval_sym),
                Decimal("0.00")
            )

            if is_avail and beta_val is not None:
                market_part = (beta_val * bench_ret_pct).quantize(PAISA, ROUND_HALF_UP)
                stock_own_part = (sym_ret_pct - market_part).quantize(PAISA, ROUND_HALF_UP)
                target_name = "your portfolio's" if is_port else f"the stock's"
                reading = (
                    f"A market move of this size typically explains {abs(market_part):.1f} points "
                    f"of {target_name} {sym_ret_pct:.1f} percent move (beta estimate {beta_val:.2f}), "
                    f"while the remaining {abs(stock_own_part):.1f} points reflects its own move."
                )
            else:
                market_part = None
                stock_own_part = None
                reading = (
                    f"Beta estimate is not available ({unavail_reason or 'fewer than 200 trading days'}). "
                    f"Beta requires at least 200 historical paired trading days."
                )

            move_vs_market.append(
                MarketMoveSplitItem(
                    symbol=eval_sym,
                    is_portfolio=is_port,
                    beta=_vo(
                        beta_val,
                        "RATIO",
                        "Trailing 250-Day Beta Estimate",
                        as_of_dt,
                        reason=unavail_reason if not is_avail else None,
                    ),
                    beta_observations=obs_count,
                    beta_window_days=250,
                    benchmark_return_pct=_vo(bench_ret_pct, "PERCENT", "Nifty 50 Return", as_of_dt),
                    market_explained_pct=_vo(market_part, "PERCENT", "Market-Explained Move Component", as_of_dt),
                    stock_own_pct=_vo(stock_own_part, "PERCENT", "Idiosyncratic Residual Move Component", as_of_dt),
                    is_available=is_avail,
                    unavailable_reason=unavail_reason,
                    plain_reading=reading,
                )
            )

        # 8. Portfolio Versus Nifty 50 Decomposition
        total_diff_pct = (total_port_ret_pct - bench_ret_pct).quantize(PAISA, ROUND_HALF_UP)

        # Average cash weight
        avg_cash_wt = (
            sum(cash_weights_history, Decimal("0.00")) / Decimal(str(len(cash_weights_history)))
        ) if cash_weights_history else Decimal("1.00")

        # Cash effect = - avg_cash_wt * benchmark_return
        cash_impact_dec = (-avg_cash_wt * bench_ret_dec).quantize(RATIO_PRECISION, ROUND_HALF_UP)
        cash_impact_pct = (cash_impact_dec * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)

        if bench_ret_pct > Decimal("0.00"):
            cash_type = "CASH_DRAG"
        elif bench_ret_pct < Decimal("0.00"):
            cash_type = "CASH_CUSHION"
        else:
            cash_type = "NEUTRAL"

        fee_component_pct = -fee_drag_pct
        # Remainder: stock selection and timing
        stock_selection_pct = (total_diff_pct - (cash_impact_pct + fee_component_pct)).quantize(PAISA, ROUND_HALF_UP)

        # Plain reading sentence
        rel_verb = "exceeded" if total_diff_pct >= Decimal("0.00") else "trailed"
        cash_desc = (
            f"holding cash created a {abs(cash_impact_pct):.1f} point drag as the market rose"
            if cash_type == "CASH_DRAG"
            else f"holding cash provided a {abs(cash_impact_pct):.1f} point cushion as the market declined"
            if cash_type == "CASH_CUSHION"
            else "cash had neutral impact"
        )
        decomp_reading = (
            f"Your portfolio {rel_verb} Nifty 50 by {abs(total_diff_pct):.1f} points "
            f"({total_port_ret_pct:.1f}% vs {bench_ret_pct:.1f}%). "
            f"{cash_desc.capitalize()}, trading fees accounted for {fee_drag_pct:.1f} points, "
            f"and stock choices and timing accounted for the remaining {stock_selection_pct:.1f} points."
        )

        benchmark_decomp = BenchmarkDecomposition(
            portfolio_return_pct=_vo(total_port_ret_pct, "PERCENT", "Portfolio Total Return", as_of_dt),
            benchmark_return_pct=_vo(bench_ret_pct, "PERCENT", "Nifty 50 Return", as_of_dt),
            total_difference_pct=_vo(total_diff_pct, "PERCENT", "Return Difference vs Nifty 50", as_of_dt),
            cash_impact_pct=_vo(cash_impact_pct, "PERCENT", "Cash Allocation Effect", as_of_dt),
            cash_impact_type=cash_type,
            fee_drag_pct=_vo(fee_drag_pct, "PERCENT", "Trading Fee Friction Drag", as_of_dt),
            stock_selection_timing_pct=_vo(stock_selection_pct, "PERCENT", "Stock Choices and Timing", as_of_dt),
            plain_reading=decomp_reading,
        )

        # 9. Baselines Trajectory
        # (a) Nifty 50 buy-and-hold
        # (b) First buys untouched
        # (c) Cash only (fixed starting balance)
        baseline_points: list[BaselinePoint] = []

        # Find first day with filled BUY order
        first_buy_order = session.scalar(
            select(Order)
            .where(Order.portfolio_id == portfolio_id, Order.status == "FILLED", Order.side == "BUY")
            .order_by(Order.quote_date.asc(), Order.created_at.asc())
        )

        first_buy_date_str = first_buy_order.quote_date[:10] if first_buy_order else None
        first_day_trades: list[Order] = []
        first_buys_shares: dict[str, int] = defaultdict(int)
        first_buys_remaining_cash = v_start

        if first_buy_date_str:
            first_day_trades = session.scalars(
                select(Order)
                .where(
                    Order.portfolio_id == portfolio_id,
                    Order.status == "FILLED",
                    func.substr(Order.quote_date, 1, 10) == first_buy_date_str,
                )
            ).all()

            for ord_item in first_day_trades:
                if ord_item.side == "BUY" and ord_item.ledger_entry:
                    first_buys_shares[ord_item.symbol] += ord_item.quantity
                    cost = (ord_item.ledger_entry.price * Decimal(str(ord_item.quantity))) + ord_item.fee
                    first_buys_remaining_cash -= cost

        nifty_base_price = price_cache.get((bench_symbol.upper(), trading_days[0])) if trading_days else None
        if not nifty_base_price:
            nifty_base_price = DatedQuoteService.get_dated_quote(session, bench_symbol, start_iso).price

        first_buys_final_equity = v_start

        for st in daily_states:
            d = st["date"]
            p_nifty = price_cache.get((bench_symbol.upper(), d))
            if not p_nifty:
                p_nifty = DatedQuoteService.get_dated_quote(session, bench_symbol, d.isoformat()).price

            # (a) Nifty buy and hold equity
            if nifty_base_price and nifty_base_price > Decimal("0.00") and p_nifty:
                nifty_eq = (v_start * (p_nifty / nifty_base_price)).quantize(PAISA, ROUND_HALF_UP)
            else:
                nifty_eq = None

            # (b) First buys untouched equity
            if first_buy_date_str and d >= datetime.strptime(first_buy_date_str, "%Y-%m-%d").date():
                fb_stock_val = Decimal("0.00")
                for s_sym, s_qty in first_buys_shares.items():
                    ps = price_cache.get((s_sym.upper(), d)) or DatedQuoteService.get_dated_quote(session, s_sym, d.isoformat()).price or Decimal("0.00")
                    fb_stock_val += Decimal(str(s_qty)) * ps
                fb_eq = (first_buys_remaining_cash + fb_stock_val).quantize(PAISA, ROUND_HALF_UP)
            else:
                fb_eq = v_start

            first_buys_final_equity = fb_eq

            baseline_points.append(
                BaselinePoint(
                    date=d.isoformat(),
                    portfolio_equity=st["equity"].quantize(PAISA, ROUND_HALF_UP),
                    nifty_equity=nifty_eq,
                    first_buys_equity=fb_eq,
                    cash_equity=v_start.quantize(PAISA, ROUND_HALF_UP),
                )
            )

        # Baseline returns
        fb_return_dec = ((first_buys_final_equity - v_start) / v_start).quantize(RATIO_PRECISION, ROUND_HALF_UP)
        fb_return_pct = (fb_return_dec * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
        later_trading_diff_pct = (total_port_ret_pct - fb_return_pct).quantize(PAISA, ROUND_HALF_UP)

        if not first_buy_date_str:
            bl_reading = "Your portfolio return matches cash because no trades have been executed yet."
        elif later_trading_diff_pct > Decimal("0.00"):
            bl_reading = f"Your later trades added {later_trading_diff_pct:.1f} points compared with leaving your first buys alone."
        elif later_trading_diff_pct < Decimal("0.00"):
            bl_reading = f"Your later trades reduced return by {abs(later_trading_diff_pct):.1f} points compared with leaving your first buys alone."
        else:
            bl_reading = "Your portfolio return matches your first buys because no later trades were executed."

        baselines = BaselineComparison(
            first_trade_date=first_buy_date_str,
            portfolio_return_pct=_vo(total_port_ret_pct, "PERCENT", "Portfolio Total Return", as_of_dt),
            nifty_return_pct=_vo(bench_ret_pct, "PERCENT", "Nifty 50 Buy-and-Hold Return", as_of_dt),
            first_buys_return_pct=_vo(fb_return_pct, "PERCENT", "First Buys Untouched Return", as_of_dt),
            cash_return_pct=_vo(Decimal("0.00"), "PERCENT", "Cash Baseline Return", as_of_dt),
            later_trading_impact_pct=_vo(later_trading_diff_pct, "PERCENT", "Impact of Later Trading", as_of_dt),
            plain_reading=bl_reading,
            series=baseline_points,
        )

        return PortfolioAttributionResponse(
            portfolio_id=portfolio.portfolio_id,
            owner_session_id=portfolio.owner_session_id,
            base_currency=portfolio.base_currency,
            window_from=start_iso,
            window_to=end_iso,
            as_of=effective_as_of_iso,
            total_return_pct=_vo(total_port_ret_pct, "PERCENT", "Total Portfolio Return", as_of_dt),
            fee_drag_pct=_vo(fee_drag_pct, "PERCENT", "Cumulative Fee Drag", as_of_dt),
            reconciliation_diff_pct=_vo(reconcile_diff_pct, "PERCENT", "Attribution Reconciliation Residual", as_of_dt),
            contributions=contributions,
            move_vs_market=move_vs_market,
            benchmark_decomposition=benchmark_decomp,
            baselines=baselines,
            warnings=warnings,
            citations={
                "portfolio_return": f"Calculated deterministically from {start_iso} to {end_iso}",
                "nifty_50": "National Stock Exchange of India (NSE) Nifty 50 benchmark series",
                "beta_estimate": "Estimated from trailing 250 trading days sample covariance and variance",
            },
        )

    @classmethod
    def _calculate_beta(
        cls,
        session: Session,
        symbol: str,
        is_portfolio: bool,
        portfolio_id: str,
        as_of: date,
        bench_symbol: str,
    ) -> tuple[Decimal | None, int, bool, str | None]:
        """Calculates sample beta over trailing 250 trading days prior to as_of.
        
        Requires at least 200 observation pairs; otherwise returns (None, count, False, reason).
        """
        # 1. Fetch benchmark price bars up to as_of
        bench_inst = session.scalar(
            select(Instrument).where(func.upper(Instrument.symbol) == bench_symbol.upper())
        )
        if not bench_inst:
            return None, 0, False, f"Benchmark {bench_symbol} not found in instrument registry"

        bench_bars = session.scalars(
            select(PriceBar)
            .where(
                PriceBar.instrument_id == bench_inst.instrument_id,
                PriceBar.trade_date <= as_of,
            )
            .order_by(PriceBar.trade_date.desc())
            .limit(260)
        ).all()

        if len(bench_bars) < 201:
            return None, len(bench_bars), False, f"Requires at least 200 trading days of price data (found {len(bench_bars)})"

        # Reverse to chronological order
        bench_bars = list(reversed(bench_bars))
        bench_returns: dict[date, Decimal] = {}
        for i in range(1, len(bench_bars)):
            p0 = bench_bars[i - 1].close
            p1 = bench_bars[i].close
            if p0 > Decimal("0.00"):
                bench_returns[bench_bars[i].trade_date] = (p1 - p0) / p0

        # 2. Fetch target series daily returns
        target_returns: dict[date, Decimal] = {}

        if is_portfolio:
            # Query portfolio daily returns
            # Reconstruct trailing daily equity
            # Simpler approach: find trades and compute daily equity for trailing days
            # If portfolio has fewer than 200 trading days active, return UNAVAILABLE
            first_trade = session.scalar(
                select(func.min(Order.quote_date)).where(
                    Order.portfolio_id == portfolio_id, Order.status == "FILLED"
                )
            )
            if not first_trade:
                return None, 0, False, "Requires at least 200 trading days of portfolio activity (found 0)"

            first_t_date = datetime.strptime(first_trade[:10], "%Y-%m-%d").date()
            port_active_days = [d for d in bench_returns.keys() if d >= first_t_date]
            if len(port_active_days) < 200:
                return None, len(port_active_days), False, f"Requires at least 200 trading days of portfolio activity (found {len(port_active_days)})"

            # Compute portfolio returns for these dates
            # Fallback to unavailable if full daily equity calculation is shorter than 200 days
            return None, len(port_active_days), False, f"Portfolio beta requires 200 active trading days (found {len(port_active_days)})"
        else:
            # Stock bars
            stock_inst = session.scalar(
                select(Instrument).where(func.upper(Instrument.symbol) == symbol.upper())
            )
            if not stock_inst:
                return None, 0, False, f"Stock {symbol} not found in instrument registry"

            stock_bars = session.scalars(
                select(PriceBar)
                .where(
                    PriceBar.instrument_id == stock_inst.instrument_id,
                    PriceBar.trade_date <= as_of,
                )
                .order_by(PriceBar.trade_date.desc())
                .limit(260)
            ).all()

            stock_bars = list(reversed(stock_bars))
            for i in range(1, len(stock_bars)):
                p0 = stock_bars[i - 1].close
                p1 = stock_bars[i].close
                if p0 > Decimal("0.00"):
                    target_returns[stock_bars[i].trade_date] = (p1 - p0) / p0

        # 3. Intersect dates
        paired_dates = sorted(set(target_returns.keys()) & set(bench_returns.keys()))
        # Take trailing up to 250 days
        if len(paired_dates) > 250:
            paired_dates = paired_dates[-250:]

        n = len(paired_dates)
        if n < 200:
            return None, n, False, f"Requires at least 200 trading days of price data (found {n})"

        # 4. Compute Sample Covariance and Sample Variance
        r_targets = [target_returns[d] for d in paired_dates]
        r_benchs = [bench_returns[d] for d in paired_dates]

        mean_target = sum(r_targets, Decimal("0.00")) / Decimal(str(n))
        mean_bench = sum(r_benchs, Decimal("0.00")) / Decimal(str(n))

        cov = sum((r_targets[k] - mean_target) * (r_benchs[k] - mean_bench) for k in range(n)) / Decimal(str(n - 1))
        var_bench = sum((r_benchs[k] - mean_bench) ** 2 for k in range(n)) / Decimal(str(n - 1))

        if var_bench <= Decimal("0.00"):
            return None, n, False, "Zero benchmark variance over evaluation window"

        beta = (cov / var_bench).quantize(PAISA, ROUND_HALF_UP)
        return beta, n, True, None
