"""
M4.10: Practice Goals Library Service.
Evaluates factual, non-judgmental educational checklists for the virtual portfolio.
Zero advice, zero scores, zero points, zero streaks.
"""
from datetime import date
from decimal import Decimal
from typing import List

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.instruments import Instrument
from app.models.portfolio import Holding, LedgerEntry, Order, Portfolio
from app.schemas.portfolio_extras import PracticeGoalItem, PracticeGoalsResponse
from app.services.m4_portfolio.simulation_clock import get_view_date
from app.services.m4_portfolio.quote_service import DatedQuoteService

PAISA = Decimal("0.01")


class PracticeGoalsService:
    """Service to evaluate factual, educational practice checklists."""

    @classmethod
    def evaluate_goals(
        cls,
        session: Session,
        portfolio_id: str,
    ) -> PracticeGoalsResponse:
        portfolio = session.scalar(
            select(Portfolio).where(Portfolio.portfolio_id == portfolio_id)
        )
        if not portfolio:
            raise ValueError(f"Portfolio '{portfolio_id}' not found")

        as_of_date = get_view_date(portfolio, session)

        # 1. Reconstruct cash and positions as of as_of_date
        # Ledger cash
        ledger_entries = session.scalars(
            select(LedgerEntry)
            .join(Order, LedgerEntry.order_id == Order.order_id)
            .where(
                LedgerEntry.portfolio_id == portfolio_id,
                func.date(Order.quote_date) <= as_of_date,
            )
        ).all()

        current_cash = Decimal(str(portfolio.starting_cash))
        total_fees = Decimal("0.00")
        for le in ledger_entries:
            current_cash += Decimal(str(le.cash_delta))
            if le.fee:
                total_fees += Decimal(str(le.fee))

        # Reconstruct holdings up to as_of_date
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

        # Value holdings as of as_of_date
        holding_values: dict[str, Decimal] = {}
        symbol_sectors: dict[str, str] = {}
        for sym, qty in active_holdings.items():
            quote = DatedQuoteService.get_dated_quote(session, sym, as_of_date)
            price = quote.price if quote and quote.price else Decimal("0.00")
            val = price * Decimal(qty)
            holding_values[sym] = val

            # Instrument sector
            inst = session.scalar(select(Instrument).where(Instrument.symbol == sym))
            symbol_sectors[sym] = inst.sector if (inst and inst.sector) else "Unclassified"

        holdings_total_val = sum(holding_values.values(), Decimal("0.00"))
        total_equity = current_cash + holdings_total_val
        starting_cash_dec = Decimal(str(portfolio.starting_cash))

        goals: List[PracticeGoalItem] = []

        # Goal 1: Sector Diversification
        distinct_sectors = {sec for sec in symbol_sectors.values() if sec != "Unclassified"}
        sector_count = len(distinct_sectors)
        if sector_count >= 3:
            s1_status = "MET"
            s1_exp = f"Holdings currently span {sector_count} distinct sector(s): {', '.join(sorted(distinct_sectors))}."
        elif sector_count > 0:
            s1_status = "IN_PROGRESS"
            s1_exp = f"Holdings currently span {sector_count} sector(s): {', '.join(sorted(distinct_sectors))}. Target is 3 or more sectors."
        else:
            s1_status = "NOT_MET"
            s1_exp = "No sector-classified equity positions currently held."

        goals.append(
            PracticeGoalItem(
                id="sector_diversification",
                title="Sector Diversification",
                category="Diversification",
                description="Spreading capital across multiple economic sectors to limit single-industry impact.",
                target_description="Holdings spread across at least 3 distinct sectors",
                current_value_display=f"{sector_count} sector(s)",
                status=s1_status,
                explanation=s1_exp,
            )
        )

        # Goal 2: Single-Stock Concentration Limit
        if total_equity > Decimal("0.00") and active_holdings:
            max_symbol = max(holding_values, key=holding_values.get)
            max_val = holding_values[max_symbol]
            max_weight = (max_val / total_equity) * Decimal("100")
            if max_weight <= Decimal("25.0"):
                s2_status = "MET"
                s2_exp = f"Largest holding is {max_symbol} representing {max_weight:.1f}% of total portfolio value (under 25% threshold)."
            else:
                s2_status = "NOT_MET"
                s2_exp = f"Largest holding is {max_symbol} representing {max_weight:.1f}% of total portfolio value (exceeds 25% threshold)."
            current_s2_val = f"{max_weight:.1f}% ({max_symbol})"
        else:
            s2_status = "IN_PROGRESS"
            s2_exp = "No equity positions currently held in portfolio."
            current_s2_val = "0.0%"

        goals.append(
            PracticeGoalItem(
                id="single_stock_cap",
                title="Single-Stock Concentration Limit",
                category="Risk",
                description="Limiting portfolio allocation to any single stock to avoid idiosyncratic exposure.",
                target_description="No single stock exceeds 25% of total portfolio value",
                current_value_display=current_s2_val,
                status=s2_status,
                explanation=s2_exp,
            )
        )

        # Goal 3: Cash Buffer
        if total_equity > Decimal("0.00"):
            cash_pct = (current_cash / total_equity) * Decimal("100")
            if cash_pct >= Decimal("10.0"):
                s3_status = "MET"
                s3_exp = f"Cash reserve is ₹{current_cash:,.2f} ({cash_pct:.1f}% of total equity), maintaining the 10% liquidity buffer."
            else:
                s3_status = "NOT_MET"
                s3_exp = f"Cash reserve is ₹{current_cash:,.2f} ({cash_pct:.1f}% of total equity), below the 10% liquidity buffer."
            current_s3_val = f"{cash_pct:.1f}%"
        else:
            s3_status = "MET"
            s3_exp = "Portfolio currently held 100% in cash."
            current_s3_val = "100.0%"

        goals.append(
            PracticeGoalItem(
                id="cash_cushion",
                title="Cash Cushion",
                category="Buffer",
                description="Holding cash reserves for transactional liquidity and flexibility.",
                target_description="At least 10% of portfolio value kept in cash",
                current_value_display=current_s3_val,
                status=s3_status,
                explanation=s3_exp,
            )
        )

        # Goal 4: Cost Discipline
        if starting_cash_dec > Decimal("0.00"):
            fee_pct = (total_fees / starting_cash_dec) * Decimal("100")
            if fee_pct <= Decimal("0.50"):
                s4_status = "MET"
                s4_exp = f"Cumulative trading fees are ₹{total_fees:,.2f} ({fee_pct:.2f}% of starting capital), within the 0.5% threshold."
            else:
                s4_status = "NOT_MET"
                s4_exp = f"Cumulative trading fees are ₹{total_fees:,.2f} ({fee_pct:.2f}% of starting capital), exceeding the 0.5% threshold."
            current_s4_val = f"{fee_pct:.2f}% (₹{total_fees:,.2f})"
        else:
            s4_status = "MET"
            s4_exp = "No trading fees recorded."
            current_s4_val = "0.00%"

        goals.append(
            PracticeGoalItem(
                id="cost_discipline",
                title="Cost Discipline",
                category="Cost",
                description="Monitoring cumulative brokerage and turnover charges relative to starting capital.",
                target_description="Total trading fees kept below 0.5% of starting capital",
                current_value_display=current_s4_val,
                status=s4_status,
                explanation=s4_exp,
            )
        )

        return PracticeGoalsResponse(
            portfolio_id=portfolio.portfolio_id,
            as_of_date=as_of_date,
            mode=portfolio.mode.value if hasattr(portfolio.mode, "value") else str(portfolio.mode),
            goals=goals,
        )
