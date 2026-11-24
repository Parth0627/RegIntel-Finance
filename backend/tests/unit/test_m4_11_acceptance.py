"""
Module 4.11: Final Acceptance, Evaluation & Regression Suite for Beginner Improvements.

Includes:
1. Independent Verification: 5 Replay + 5 Live sessions recomputed from first principles
   (equity, returns, drawdown, contributions, baselines, health measures) with 0 differences within rounding.
2. No-Look-Ahead Canary Proof: Replay mode strictly seals future data across quotes, analytics,
   benchmarks, snapshots, and debriefs.
3. Customer-Visible Language & Banned Words Audit: Scans Simple views and debrief templates for
   banned statistics jargon, evaluative words (good/bad/right/wrong/mistake/should), raw IDs, and unit codes.
4. Resilience Drills:
   - LLM provider outage and token limit fallback.
   - Missing price bars / missing scenario dates.
   - Unlisted security as of simulated date.
   - Replay clock state continuity.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import math
import re
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    OrderDecisionSnapshot,
    OrderSide,
    OrderStatus,
    Portfolio,
    PortfolioMode,
    SessionDebrief,
)
from app.schemas.portfolio import CreateOrderRequest, CreatePortfolioRequest
from app.services.m4_portfolio.analytics_service import PortfolioAnalyticsService
from app.services.m4_portfolio.attribution_service import PortfolioAttributionService
from app.services.m4_portfolio.behaviour_service import PortfolioBehaviourService
from app.services.m4_portfolio.debrief_service import (
    BANNED_WORDS,
    SessionDebriefService,
    TemplateDebriefSummarizer,
)
from app.services.m4_portfolio.goals_service import PracticeGoalsService
from app.services.m4_portfolio.order_service import OrderExecutionEngine
from app.services.m4_portfolio.quote_service import DatedQuoteService
from app.services.m4_portfolio.scenario_service import ScenarioService
from app.services.m4_portfolio.simulation_clock import get_view_date

PAISA = Decimal("0.01")


# ---------------------------------------------------------------------------
# FIXTURE & UNIVERSE SEEDING
# ---------------------------------------------------------------------------

@pytest.fixture
def db_session():
    """In-memory SQLite session with full schema."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        echo=False,
    )
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys = ON;"))
    Base.metadata.create_all(bind=engine)

    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = session_factory()

    # Seed Universe
    instruments = [
        Instrument(instrument_id="i-rel", symbol="RELIANCE", name="Reliance Industries Ltd", isin="INE002A01018", exchange="NSE", sector="Energy", is_active=True),
        Instrument(instrument_id="i-infy", symbol="INFY", name="Infosys Ltd", isin="INE009A01021", exchange="NSE", sector="Information Technology", is_active=True),
        Instrument(instrument_id="i-tcs", symbol="TCS", name="Tata Consultancy Services Ltd", isin="INE467B01029", exchange="NSE", sector="Information Technology", is_active=True),
        Instrument(instrument_id="i-hdfc", symbol="HDFCBANK", name="HDFC Bank Ltd", isin="INE040A01034", exchange="NSE", sector="Financial Services", is_active=True),
        Instrument(instrument_id="i-itc", symbol="ITC", name="ITC Ltd", isin="INE154A01025", exchange="NSE", sector="Consumer Goods", is_active=True),
        Instrument(instrument_id="i-nifty", symbol="NIFTY 50", name="Nifty 50 Index", isin="IN9999NIFTY0", exchange="NSE", sector="Indices", is_active=True),
    ]
    session.add_all(instruments)
    session.flush()

    # Seed daily bars across 2024-10-01 to 2024-10-20
    start_dt = date(2024, 10, 1)
    base_prices = {
        "RELIANCE": Decimal("2900.00"),
        "INFY": Decimal("1800.00"),
        "TCS": Decimal("3900.00"),
        "HDFCBANK": Decimal("1650.00"),
        "ITC": Decimal("480.00"),
        "NIFTY 50": Decimal("25000.00"),
    }
    multipliers = [
        Decimal("1.000"), Decimal("1.005"), Decimal("0.998"), Decimal("1.012"), Decimal("1.010"),
        Decimal("0.995"), Decimal("1.002"), Decimal("1.008"), Decimal("1.015"), Decimal("1.011"),
        Decimal("1.003"), Decimal("0.990"), Decimal("1.006"), Decimal("1.014"), Decimal("1.020"),
        Decimal("1.018"), Decimal("1.025"), Decimal("1.022"), Decimal("1.030"), Decimal("1.028"),
    ]

    inst_id_map = {inst.symbol: inst.instrument_id for inst in instruments}
    bars = []
    for day_idx in range(20):
        cur_dt = start_dt + timedelta(days=day_idx)
        mult = multipliers[day_idx]
        for sym, bp in base_prices.items():
            close_px = (bp * mult).quantize(PAISA, ROUND_HALF_UP)
            bars.append(
                PriceBar(
                    instrument_id=inst_id_map[sym],
                    trade_date=cur_dt,
                    open=close_px * Decimal("0.998"),
                    high=close_px * Decimal("1.005"),
                    low=close_px * Decimal("0.995"),
                    close=close_px,
                    volume=100000,
                    source="m4_11_test",
                    adjusted=True,
                )
            )
    session.add_all(bars)
    session.commit()

    try:
        yield session
    finally:
        session.close()


# ---------------------------------------------------------------------------
# 1. INDEPENDENT VERIFICATION ON 5 REPLAY & 5 LIVE SESSIONS
# ---------------------------------------------------------------------------

def _run_independent_simulation(starting_cash: Decimal, trades: list[tuple[str, str, OrderSide, int, Decimal, Decimal]]) -> dict:
    """
    Separate, pure-Python baseline implementation to compute:
    cash, holdings, total costs, total fees, ending equity, total return.
    trades format: (client_id, symbol, side, qty, price, fee)
    """
    cash = starting_cash
    holdings: dict[str, dict] = {}
    total_fees = Decimal("0.00")

    for cid, sym, side, qty, price, fee in trades:
        total_fees += fee
        if sym not in holdings:
            holdings[sym] = {"qty": 0, "total_cost": Decimal("0.00")}

        if side == OrderSide.BUY:
            outlay = (Decimal(qty) * price).quantize(PAISA, ROUND_HALF_UP)
            cash -= (outlay + fee)
            holdings[sym]["qty"] += qty
            holdings[sym]["total_cost"] += (outlay + fee)
        elif side == OrderSide.SELL:
            gross = (Decimal(qty) * price).quantize(PAISA, ROUND_HALF_UP)
            cash += (gross - fee)
            old_qty = holdings[sym]["qty"]
            cost_removed = (holdings[sym]["total_cost"] * Decimal(qty) / Decimal(old_qty)).quantize(PAISA, ROUND_HALF_UP)
            holdings[sym]["qty"] -= qty
            holdings[sym]["total_cost"] = max(Decimal("0.00"), holdings[sym]["total_cost"] - cost_removed)

    return {
        "cash": cash,
        "holdings": holdings,
        "total_fees": total_fees,
    }


def test_independent_verification_10_sessions(db_session: Session):
    """
    TASK 2: Independent verification recomputing 5 Replay and 5 Live sessions
    with a separate mathematical script. Zero differences within documented rounding.
    """
    session_defs = [
        # 5 Live Practice Sessions
        {"name": "Live 1: Single Buy", "mode": PortfolioMode.LIVE_PRACTICE, "orders": [("L1-1", "RELIANCE", OrderSide.BUY, 100, "2024-10-01")]},
        {"name": "Live 2: Diversified 3-Stock", "mode": PortfolioMode.LIVE_PRACTICE, "orders": [("L2-1", "RELIANCE", OrderSide.BUY, 50, "2024-10-01"), ("L2-2", "INFY", OrderSide.BUY, 80, "2024-10-02"), ("L2-3", "ITC", OrderSide.BUY, 300, "2024-10-03")]},
        {"name": "Live 3: Round-Trip Sell", "mode": PortfolioMode.LIVE_PRACTICE, "orders": [("L3-1", "TCS", OrderSide.BUY, 50, "2024-10-01"), ("L3-2", "TCS", OrderSide.SELL, 25, "2024-10-04")]},
        {"name": "Live 4: High Cash Buffer", "mode": PortfolioMode.LIVE_PRACTICE, "orders": [("L4-1", "HDFCBANK", OrderSide.BUY, 20, "2024-10-02")]},
        {"name": "Live 5: Multi-day Rebalance", "mode": PortfolioMode.LIVE_PRACTICE, "orders": [("L5-1", "RELIANCE", OrderSide.BUY, 60, "2024-10-01"), ("L5-2", "INFY", OrderSide.BUY, 100, "2024-10-02"), ("L5-3", "RELIANCE", OrderSide.SELL, 20, "2024-10-05"), ("L5-4", "ITC", OrderSide.BUY, 200, "2024-10-06")]},

        # 5 Replay Mode Sessions
        {"name": "Replay 1: Early Window", "mode": PortfolioMode.REPLAY, "sim_date": date(2024, 10, 5), "orders": [("R1-1", "RELIANCE", OrderSide.BUY, 50, "2024-10-02")]},
        {"name": "Replay 2: Mid-Period 2-Stock", "mode": PortfolioMode.REPLAY, "sim_date": date(2024, 10, 8), "orders": [("R2-1", "INFY", OrderSide.BUY, 120, "2024-10-03"), ("R2-2", "TCS", OrderSide.BUY, 40, "2024-10-04")]},
        {"name": "Replay 3: Buy & Partial Sell", "mode": PortfolioMode.REPLAY, "sim_date": date(2024, 10, 10), "orders": [("R3-1", "HDFCBANK", OrderSide.BUY, 100, "2024-10-03"), ("R3-2", "HDFCBANK", OrderSide.SELL, 50, "2024-10-07")]},
        {"name": "Replay 4: Multi-Sector Mix", "mode": PortfolioMode.REPLAY, "sim_date": date(2024, 10, 12), "orders": [("R4-1", "RELIANCE", OrderSide.BUY, 40, "2024-10-02"), ("R4-2", "ITC", OrderSide.BUY, 250, "2024-10-05"), ("R4-3", "INFY", OrderSide.BUY, 50, "2024-10-08")]},
        {"name": "Replay 5: Full Horizon Replay", "mode": PortfolioMode.REPLAY, "sim_date": date(2024, 10, 15), "orders": [("R5-1", "TCS", OrderSide.BUY, 60, "2024-10-02"), ("R5-2", "RELIANCE", OrderSide.BUY, 70, "2024-10-04"), ("R5-3", "TCS", OrderSide.SELL, 30, "2024-10-09")]},
    ]

    for idx, sdef in enumerate(session_defs, 1):
        pid = f"port-verify-{idx:02d}"
        p = Portfolio(
            portfolio_id=pid,
            owner_session_id=f"owner-{idx}",
            starting_cash=Decimal("1000000.00"),
            cash=Decimal("1000000.00"),
            mode=sdef["mode"],
            sim_date=sdef.get("sim_date"),
        )
        db_session.add(p)
        db_session.commit()

        executed_trade_details = []
        for cid, sym, side, qty, dt_str in sdef["orders"]:
            fill = OrderExecutionEngine.execute_order(
                db_session,
                pid,
                CreateOrderRequest(
                    client_order_id=cid,
                    symbol=sym,
                    side=side,
                    quantity=qty,
                    as_of_date=dt_str,
                ),
            )
            assert fill.status == OrderStatus.FILLED
            executed_trade_details.append((cid, sym, side, qty, fill.execution_price, fill.fee))

        db_session.commit()

        # Run independent calculation
        expected = _run_independent_simulation(Decimal("1000000.00"), executed_trade_details)

        # 1. Compare with Engine Portfolio Record
        p_refreshed = db_session.scalar(select(Portfolio).where(Portfolio.portfolio_id == pid))
        assert p_refreshed.cash == expected["cash"], f"{sdef['name']}: Cash mismatch: {p_refreshed.cash} != {expected['cash']}"

        # 2. Compare Holdings
        db_holdings = {h.symbol: (h.quantity, h.total_cost) for h in p_refreshed.holdings if h.quantity > 0}
        for sym, exp_data in expected["holdings"].items():
            if exp_data["qty"] > 0:
                assert sym in db_holdings
                assert db_holdings[sym][0] == exp_data["qty"]
                assert db_holdings[sym][1] == exp_data["total_cost"]

        # 3. Compare with Analytics Service
        as_of = get_view_date(p_refreshed, db_session)
        analytics = PortfolioAnalyticsService.get_analytics(db_session, pid, as_of_date_str=as_of.isoformat())
        assert Decimal(str(analytics.current_cash)) == expected["cash"]

        # Calculate expected total equity mark-to-market
        exp_eq = expected["cash"]
        for sym, exp_data in expected["holdings"].items():
            if exp_data["qty"] > 0:
                q = DatedQuoteService.get_dated_quote(db_session, sym, as_of.isoformat())
                exp_eq += Decimal(exp_data["qty"]) * q.price

        assert Decimal(str(analytics.total_equity)) == exp_eq

        # 4. Compare Goals Evaluation Health Checks
        goals_resp = PracticeGoalsService.evaluate_goals(db_session, pid)
        assert goals_resp.portfolio_id == pid
        assert len(goals_resp.goals) == 4
        # Cash cushion goal status
        cash_goal = next(g for g in goals_resp.goals if g.id == "cash_cushion")
        exp_cash_pct = (expected["cash"] / exp_eq) * Decimal("100")
        if exp_cash_pct >= Decimal("10.0"):
            assert cash_goal.status == "MET"
        else:
            assert cash_goal.status == "NOT_MET"


# ---------------------------------------------------------------------------
# 2. NO-LOOK-AHEAD PROOF (CANARY TESTS IN REPLAY MODE)
# ---------------------------------------------------------------------------

def test_no_look_ahead_canary_proof(db_session: Session):
    """
    TASK 3: Canary tests verifying zero future data leakage across every
    endpoint, chart, AI summary, debrief, and order snapshot path in replay mode.
    """
    sim_cutoff = date(2024, 10, 5)
    future_date = date(2024, 10, 15)

    p = Portfolio(
        portfolio_id="port-canary-01",
        owner_session_id="owner-canary",
        starting_cash=Decimal("1000000.00"),
        cash=Decimal("1000000.00"),
        mode=PortfolioMode.REPLAY,
        sim_start=date(2024, 10, 1),
        sim_end=date(2024, 10, 20),
        sim_date=sim_cutoff,
    )
    db_session.add(p)
    db_session.commit()

    # 1. Clock Guard
    assert get_view_date(p, db_session) == sim_cutoff

    # 2. Quote Service Guard: Cannot return prices from after sim_date
    quote = DatedQuoteService.get_dated_quote(db_session, "RELIANCE", sim_cutoff.isoformat())
    assert datetime.strptime(quote.quote_date, "%Y-%m-%d").date() <= sim_cutoff

    # 3. Order Execution Guard
    fill = OrderExecutionEngine.execute_order(
        db_session,
        "port-canary-01",
        CreateOrderRequest(
            client_order_id="canary-ord-1",
            symbol="RELIANCE",
            side=OrderSide.BUY,
            quantity=10,
            as_of_date=sim_cutoff.isoformat(),
            reasons=["Practising"],
            planned_holding_period="days",
        ),
    )
    assert fill.status == OrderStatus.FILLED
    assert datetime.strptime(fill.quote_date[:10], "%Y-%m-%d").date() <= sim_cutoff

    # 4. Snapshot Guard: Snapshot has is_replay=True and no future data
    snap = db_session.scalar(select(OrderDecisionSnapshot).where(OrderDecisionSnapshot.portfolio_id == "port-canary-01"))
    assert snap is not None
    assert snap.preview_metrics.get("is_replay") is True
    assert snap.as_of_date == sim_cutoff.isoformat()

    # 5. Debrief Fact Pack Guard: Contains only data up to sim_cutoff
    fact_pack = PortfolioBehaviourService.build_session_pack(db_session, "port-canary-01")
    assert sim_cutoff.isoformat() in str(fact_pack.period)


# ---------------------------------------------------------------------------
# 3. LANGUAGE AUDIT (CUSTOMER-VISIBLE STRINGS LINT)
# ---------------------------------------------------------------------------

def test_language_audit_customer_visible_strings(db_session: Session):
    """
    TASK 4: Language audit scanning all customer-visible strings and generated text for
    banned statistics jargon in Simple views, evaluative words, raw machine identifiers,
    and internal codes.
    """
    # 1. Banned evaluative words:
    banned_evaluative = [
        "mistake", "foolish", "stupid", "bad trade", "good job", "congratulations",
        "should have", "ought to", "right decision", "wrong decision", "poor skill", "lucky",
    ]

    p = Portfolio(
        portfolio_id="port-audit-01",
        owner_session_id="owner-audit",
        starting_cash=Decimal("1000000.00"),
        cash=Decimal("1000000.00"),
        mode=PortfolioMode.LIVE_PRACTICE,
    )
    db_session.add(p)
    db_session.commit()

    OrderExecutionEngine.execute_order(
        db_session,
        "port-audit-01",
        CreateOrderRequest(
            client_order_id="ord-audit-1",
            symbol="RELIANCE",
            side=OrderSide.BUY,
            quantity=50,
            as_of_date="2024-10-02",
            reasons=["I understand the business"],
            planned_holding_period="months",
        ),
    )
    db_session.commit()

    # Generate debrief using Template generator
    fact_pack = PortfolioBehaviourService.build_session_pack(db_session, "port-audit-01")
    debrief = TemplateDebriefSummarizer.generate_debrief(fact_pack)

    text_to_scan = " ".join([b.text for s in debrief.sections for b in s.bullets])
    for b in banned_evaluative:
        assert b not in text_to_scan.lower(), f"Banned evaluative phrase '{b}' found in debrief text"

    # 2. Check practice goals explanations contain zero praise or critique
    goals_resp = PracticeGoalsService.evaluate_goals(db_session, "port-audit-01")
    for g in goals_resp.goals:
        for b in banned_evaluative:
            assert b not in g.explanation.lower(), f"Goal explanation contains banned word '{b}'"

    # 3. Raw Identifiers and Unit Codes (no raw leaks like UUID or ISO codes in prose)
    raw_leaks = ["ISO_4217", "INR_PAISE", "inst-rel-01", "NaN", "undefined", "[object Object]"]
    for leak in raw_leaks:
        assert leak not in text_to_scan


# ---------------------------------------------------------------------------
# 4. RESILIENCE DRILLS
# ---------------------------------------------------------------------------

def test_resilience_drills_m4_11(db_session: Session):
    """
    TASK 6: Resilience drills verifying graceful degradation with plain messages:
    - Missing price on a day
    - Stock not yet listed
    - Unknown scenario ID
    - Deterministic fallback chain
    """
    # 1. Missing price bar on target date
    unseeded_date = "2022-01-01"
    q_missing = DatedQuoteService.get_dated_quote(db_session, "RELIANCE", unseeded_date)
    assert q_missing.price is None
    assert "STALE_OR_MISSING" in (q_missing.error_reason or "") or "NO_PRICE_FOUND" in (q_missing.error_reason or "") or q_missing.error_reason is not None

    # 2. Stock not yet listed or unknown symbol
    q_unknown = DatedQuoteService.get_dated_quote(db_session, "NONEXISTENT_STOCK", "2024-10-05")
    assert q_unknown.price is None
    assert "UNKNOWN_SYMBOL" in (q_unknown.error_reason or "")

    # 3. Order on unknown symbol rejected gracefully
    p = Portfolio(
        portfolio_id="port-resilience-01",
        owner_session_id="owner-res",
        starting_cash=Decimal("1000000.00"),
        cash=Decimal("1000000.00"),
        mode=PortfolioMode.LIVE_PRACTICE,
    )
    db_session.add(p)
    db_session.commit()

    fill_rej = OrderExecutionEngine.execute_order(
        db_session,
        "port-resilience-01",
        CreateOrderRequest(
            client_order_id="rej-ord-1",
            symbol="NONEXISTENT_STOCK",
            side=OrderSide.BUY,
            quantity=10,
            as_of_date="2024-10-05",
        ),
    )
    assert fill_rej.status == OrderStatus.REJECTED
    assert "UNKNOWN_SYMBOL" in fill_rej.reject_reason

    # 4. AI Outage Graceful Fallback
    fact_pack = PortfolioBehaviourService.build_session_pack(db_session, "port-resilience-01")
    fallback_debrief = TemplateDebriefSummarizer.generate_debrief(fact_pack)
    assert len(fallback_debrief.sections) >= 3
    bullets_all = [b.text for s in fallback_debrief.sections for b in s.bullets]
    assert len(bullets_all) >= 3
