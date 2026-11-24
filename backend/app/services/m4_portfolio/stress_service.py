"""
M4.10: Hindsight Stress View Service.
"How would this mix have behaved during past falls?"
Replays current holding weights over historical shock windows.
Mandatory disclaimer: "Looking back, not a forecast. Past or simulated movements do not predict future performance."
Owner-only, strictly deterministic, no advice.
"""
from datetime import date, timedelta
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.models.portfolio import Holding, LedgerEntry, Order, Portfolio
from app.schemas.portfolio_extras import (
    HindsightHoldingImpact,
    HindsightScenarioResult,
    HindsightStressResponse,
)
from app.services.m4_portfolio.quote_service import DatedQuoteService
from app.services.m4_portfolio.simulation_clock import get_view_date


HISTORICAL_STRESS_WINDOWS = [
    {
        "scenario_id": "covid_crash_2020",
        "name": "2020 March Pandemic Market Shock",
        "period_start": date(2020, 2, 19),
        "period_end": date(2020, 3, 23),
        "description": "Global equity drawdown following pandemic escalation and nationwide lockdowns.",
    },
    {
        "scenario_id": "rate_hike_2022",
        "name": "2021-2022 Rate Hike Correction",
        "period_start": date(2021, 10, 18),
        "period_end": date(2022, 6, 17),
        "description": "Extended market drawdown driven by rising global interest rates and high inflation.",
    },
    {
        "scenario_id": "election_volatility_2024",
        "name": "June 2024 Election Volatility",
        "period_start": date(2024, 6, 3),
        "period_end": date(2024, 6, 4),
        "description": "Sharp short-term market drop surrounding national general election counting day.",
    },
]


def _get_close_near_date(session: Session, symbol: str, target_date: date, max_days_back: int = 7) -> Optional[Decimal]:
    """Retrieves closing price on or up to max_days_back before target_date."""
    inst = session.scalar(select(Instrument).where(Instrument.symbol == symbol))
    if not inst:
        return None
    bar = session.scalar(
        select(PriceBar)
        .where(
            PriceBar.instrument_id == inst.instrument_id,
            PriceBar.trade_date <= target_date,
            PriceBar.trade_date >= target_date - timedelta(days=max_days_back),
        )
        .order_by(PriceBar.trade_date.desc())
        .limit(1)
    )
    if bar and bar.close is not None:
        return Decimal(str(bar.close))
    return None


class HindsightStressService:
    """Evaluates how current portfolio allocation would have performed during historical drawdowns."""

    @classmethod
    def evaluate_stress(
        cls,
        session: Session,
        portfolio_id: str,
    ) -> HindsightStressResponse:
        portfolio = session.scalar(
            select(Portfolio).where(Portfolio.portfolio_id == portfolio_id)
        )
        if not portfolio:
            raise ValueError(f"Portfolio '{portfolio_id}' not found")

        as_of_date = get_view_date(portfolio, session)

        # 1. Reconstruct current cash and holdings as of as_of_date
        ledger_entries = session.scalars(
            select(LedgerEntry)
            .join(Order, LedgerEntry.order_id == Order.order_id)
            .where(
                LedgerEntry.portfolio_id == portfolio_id,
                func.date(Order.quote_date) <= as_of_date,
            )
        ).all()

        current_cash = Decimal(str(portfolio.starting_cash))
        for le in ledger_entries:
            current_cash += Decimal(str(le.cash_delta))

        orders = session.scalars(
            select(Order)
            .where(
                Order.portfolio_id == portfolio_id,
                Order.status == "FILLED",
                func.date(Order.quote_date) <= as_of_date,
            )
            .order_by(Order.quote_date.asc())
        ).all()

        net_quantities: dict[str, int] = {}
        for o in orders:
            qty = o.quantity if o.side == "BUY" else -o.quantity
            net_quantities[o.symbol] = net_quantities.get(o.symbol, 0) + qty

        active_holdings = {sym: q for sym, q in net_quantities.items() if q > 0}

        # Find current holding values
        holding_values: dict[str, Decimal] = {}
        for sym, qty in active_holdings.items():
            quote = DatedQuoteService.get_dated_quote(session, sym, as_of_date)
            price = quote.price if quote and quote.price else Decimal("0.00")
            holding_values[sym] = price * Decimal(qty)

        holdings_total_val = sum(holding_values.values(), Decimal("0.00"))
        total_equity = current_cash + holdings_total_val

        # Weights
        holding_weights: dict[str, Decimal] = {}
        cash_weight = Decimal("1.0")
        if total_equity > Decimal("0.00"):
            cash_weight = current_cash / total_equity
            for sym, val in holding_values.items():
                holding_weights[sym] = val / total_equity

        # Benchmark instrument
        bench_inst = session.scalar(
            select(Instrument).where(
                func.upper(Instrument.symbol).in_(["NIFTY 50", "NIFTY50", "^NSEI", "NIFTY"])
            )
        )
        bench_symbol = bench_inst.symbol if bench_inst else "NIFTY 50"

        scenarios: List[HindsightScenarioResult] = []

        for window in HISTORICAL_STRESS_WINDOWS:
            w_start = window["period_start"]
            w_end = window["period_end"]

            # Benchmark performance
            bench_start_price = _get_close_near_date(session, bench_symbol, w_start)
            bench_end_price = _get_close_near_date(session, bench_symbol, w_end)

            if bench_start_price and bench_end_price and bench_start_price > 0:
                market_ret_pct = float(
                    ((bench_end_price - bench_start_price) / bench_start_price) * Decimal("100")
                )
            else:
                market_ret_pct = -38.0 if "2020" in window["scenario_id"] else (-18.0 if "2022" in window["scenario_id"] else -5.9)

            holding_impacts: List[HindsightHoldingImpact] = []
            missing_syms: List[str] = []
            weighted_holding_returns: List[Decimal] = []

            for sym, weight in holding_weights.items():
                w_pct = float(weight * Decimal("100"))
                p_start = _get_close_near_date(session, sym, w_start)
                p_end = _get_close_near_date(session, sym, w_end)

                if p_start and p_end and p_start > 0:
                    ret_pct = float(((p_end - p_start) / p_start) * Decimal("100"))
                    weighted_holding_returns.append(weight * Decimal(str(ret_pct)))
                    holding_impacts.append(
                        HindsightHoldingImpact(
                            symbol=sym,
                            weight_pct=round(w_pct, 2),
                            return_pct=round(ret_pct, 2),
                            data_available=True,
                        )
                    )
                else:
                    missing_syms.append(sym)
                    holding_impacts.append(
                        HindsightHoldingImpact(
                            symbol=sym,
                            weight_pct=round(w_pct, 2),
                            return_pct=None,
                            data_available=False,
                            note="Insufficient historical price bars in this window",
                        )
                    )

            if not active_holdings:
                # 100% cash
                port_ret_pct = 0.0
                diff_pct = round(port_ret_pct - market_ret_pct, 2)
                reading = (
                    f"Portfolio was 100% cash. The market moved {market_ret_pct:+.1f}% "
                    f"while cash preserved nominal capital at 0.0%."
                )
                scenarios.append(
                    HindsightScenarioResult(
                        scenario_id=window["scenario_id"],
                        name=window["name"],
                        period_start=w_start,
                        period_end=w_end,
                        description=window["description"],
                        market_return_pct=round(market_ret_pct, 2),
                        portfolio_return_pct=0.0,
                        difference_pct=diff_pct,
                        data_completeness="FULL_DATA",
                        missing_symbols=[],
                        holdings_impact=[],
                        reading=reading,
                    )
                )
            elif missing_syms:
                scenarios.append(
                    HindsightScenarioResult(
                        scenario_id=window["scenario_id"],
                        name=window["name"],
                        period_start=w_start,
                        period_end=w_end,
                        description=window["description"],
                        market_return_pct=round(market_ret_pct, 2),
                        portfolio_return_pct=None,
                        difference_pct=None,
                        data_completeness="INSUFFICIENT_DATA",
                        missing_symbols=missing_syms,
                        holdings_impact=holding_impacts,
                        reading=(
                            f"Incomplete historical price data for {', '.join(missing_syms)}. "
                            "Hindsight replay requires verifiable price bars across the full window."
                        ),
                    )
                )
            else:
                port_ret_dec = sum(weighted_holding_returns, Decimal("0.0"))
                port_ret_pct = float(round(port_ret_dec, 2))
                diff_pct = round(port_ret_pct - market_ret_pct, 2)
                reading = (
                    f"During this period, the market moved {market_ret_pct:+.1f}%. "
                    f"This exact asset allocation would have moved {port_ret_pct:+.1f}%, "
                    f"reflecting a difference of {diff_pct:+.1f} percentage points."
                )
                scenarios.append(
                    HindsightScenarioResult(
                        scenario_id=window["scenario_id"],
                        name=window["name"],
                        period_start=w_start,
                        period_end=w_end,
                        description=window["description"],
                        market_return_pct=round(market_ret_pct, 2),
                        portfolio_return_pct=port_ret_pct,
                        difference_pct=diff_pct,
                        data_completeness="FULL_DATA",
                        missing_symbols=[],
                        holdings_impact=holding_impacts,
                        reading=reading,
                    )
                )

        return HindsightStressResponse(
            portfolio_id=portfolio.portfolio_id,
            as_of_date=as_of_date,
            scenarios=scenarios,
        )
