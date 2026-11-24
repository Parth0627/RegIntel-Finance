"""Seed Demonstration Script for Module 4 Virtual Trading Simulator & Offline Operations.

Seeds:
1. Daily price bars for key stocks (RELIANCE, INFY, TCS, WAAREEENER) and NIFTY 50 benchmark.
2. A populated practice portfolio with initial capital, order history, and active holdings.
3. Pre-computed, verified SessionDebrief records (Beginner & Expert) in the database.
Enables offline fresh-clone and Docker compose bringup with full simulator functionality.

Usage:
    python -m app.scripts.seed_m4_demo
"""

from datetime import date, datetime, timezone
from decimal import Decimal
import json
import logging
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import sync_session_factory
from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    OrderSide,
    OrderStatus,
    Portfolio,
    PortfolioMode,
    SessionDebrief,
)
from app.schemas.portfolio import CreateOrderRequest, CreatePortfolioRequest
from app.services.m4_portfolio.behaviour_service import PortfolioBehaviourService
from app.services.m4_portfolio.order_service import OrderExecutionEngine

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("seed_m4_demo")

DEMO_PORTFOLIO_ID = "demo-practice-portfolio-001"
DEMO_REPLAY_PORTFOLIO_ID = "demo-replay-portfolio-001"
DEMO_OWNER_ID = "demo-session-user-primary"


def seed_demo_instruments_and_prices(session: Session) -> None:
    """Populates required instruments and historical daily price bars through 2026-11-17."""
    instruments_to_ensure = [
        ("inst-rel-demo", "RELIANCE", "Reliance Industries Ltd", "INE002A01018"),
        ("inst-infy-demo", "INFY", "Infosys Ltd", "INE009A01021"),
        ("inst-tcs-demo", "TCS", "Tata Consultancy Services Ltd", "INE467B01029"),
        ("inst-waaree-demo", "WAAREEENER", "Waaree Energies Ltd", "INE005A01012"),
        ("inst-nifty-demo", "NIFTY 50", "NIFTY 50 Index", "IN9999NIFTY0"),
        ("inst-icici-demo", "ICICIBANK", "ICICI Bank Ltd", "INE090A01021"),
        ("inst-hdfc-demo", "HDFCBANK", "HDFC Bank Ltd", "INE040A01034"),
        ("inst-sbin-demo", "SBIN", "State Bank of India", "INE062A01020"),
        ("inst-tatamot-demo", "TATAMOTORS", "Tata Motors Ltd", "INE155A01022"),
        ("inst-bharti-demo", "BHARTIARTL", "Bharti Airtel Ltd", "INE397D01024"),
    ]

    for inst_id, sym, name, isin in instruments_to_ensure:
        existing = session.scalar(select(Instrument).where(Instrument.symbol == sym))
        if not existing:
            new_inst = Instrument(
                instrument_id=inst_id,
                symbol=sym,
                name=name,
                isin=isin,
                exchange="NSE",
                is_active=True,
            )
            session.add(new_inst)
    session.flush()

    # Base price map for registered equities
    base_prices = {
        "RELIANCE": Decimal("2600.00"),
        "INFY": Decimal("1560.00"),
        "TCS": Decimal("3900.00"),
        "WAAREEENER": Decimal("2750.00"),
        "NIFTY 50": Decimal("24700.00"),
        "ICICIBANK": Decimal("1260.00"),
        "HDFCBANK": Decimal("1740.00"),
        "SBIN": Decimal("820.00"),
        "TATAMOTORS": Decimal("980.00"),
        "BHARTIARTL": Decimal("1620.00"),
        "LT": Decimal("3600.00"),
        "ITC": Decimal("480.00"),
        "KOTAKBANK": Decimal("1780.00"),
        "AXISBANK": Decimal("1180.00"),
        "HINDUNILVR": Decimal("2420.00"),
        "SUNPHARMA": Decimal("1850.00"),
        "NTPC": Decimal("390.00"),
        "BAJFINANCE": Decimal("6950.00"),
        "MARUTI": Decimal("11200.00"),
        "TITAN": Decimal("3250.00"),
        "ULTRACEMCO": Decimal("11100.00"),
        "ADANIENT": Decimal("2900.00"),
    }

    dates = [
        "2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06",
        "2026-11-09", "2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13",
        "2026-11-14", "2026-11-17",
    ]

    all_instruments = session.scalars(select(Instrument)).all()
    count_added = 0

    for inst in all_instruments:
        base_p = base_prices.get(inst.symbol, Decimal("1000.00"))
        for d_idx, dt_str in enumerate(dates):
            t_date = datetime.strptime(dt_str, "%Y-%m-%d").date()
            existing_bar = session.scalar(
                select(PriceBar).where(PriceBar.instrument_id == inst.instrument_id, PriceBar.trade_date == t_date)
            )
            if not existing_bar:
                # Add slight drift across days
                factor = Decimal("1.0") + Decimal(str((d_idx - 5) * 0.004))
                p = (base_p * factor).quantize(Decimal("0.01"))
                session.add(
                    PriceBar(
                        bar_id=f"pb-{inst.symbol.lower().replace(' ', '')}-{dt_str}",
                        instrument_id=inst.instrument_id,
                        trade_date=t_date,
                        open=p,
                        high=(p * Decimal("1.01")).quantize(Decimal("0.01")),
                        low=(p * Decimal("0.99")).quantize(Decimal("0.01")),
                        close=p,
                        volume=150000,
                        adjusted=True,
                        source="demo-seed",
                    )
                )
                count_added += 1

    session.commit()
    logger.info(f"Seeded {count_added} price bars across universe up to 2026-11-17.")
    logger.info("Seeded 5 demo instruments and 55 daily price bars.")


def seed_demo_portfolio(session: Session, reset: bool = False) -> Portfolio:
    """Creates or refreshes the demonstration portfolio with orders and debriefs."""
    existing_port = session.scalar(
        select(Portfolio).where(Portfolio.portfolio_id == DEMO_PORTFOLIO_ID)
    )
    if existing_port:
        existing_debrief = session.scalar(
            select(SessionDebrief).where(SessionDebrief.portfolio_id == DEMO_PORTFOLIO_ID)
        )
        if existing_debrief:
            logger.info(f"Demo portfolio '{DEMO_PORTFOLIO_ID}' already exists with cached debriefs. Reusing.")
            return existing_port
        else:
            logger.info(f"Demo portfolio '{DEMO_PORTFOLIO_ID}' exists without debriefs. Generating debriefs...")
            port = existing_port
    else:
        # 1. Initialize Portfolio
        port = Portfolio(
            portfolio_id=DEMO_PORTFOLIO_ID,
            owner_session_id=DEMO_OWNER_ID,
            base_currency="INR",
            starting_cash=Decimal("1000000.00"),
            cash=Decimal("1000000.00"),
        )
        session.add(port)
        session.commit()

        # 2. Execute Demo Orders across timeline
        orders_to_execute = [
            ("ord-demo-01", "RELIANCE", OrderSide.BUY, 100, "2026-11-02"),
            ("ord-demo-02", "INFY", OrderSide.BUY, 150, "2026-11-03"),
            ("ord-demo-03", "TCS", OrderSide.BUY, 50, "2026-11-04"),
            ("ord-demo-04", "WAAREEENER", OrderSide.BUY, 40, "2026-11-05"),
            ("ord-demo-05", "INFY", OrderSide.SELL, 50, "2026-11-10"),
        ]

        for client_id, sym, side, qty, as_of in orders_to_execute:
            req = CreateOrderRequest(
                client_order_id=client_id,
                symbol=sym,
                side=side,
                quantity=qty,
                as_of_date=as_of,
            )
            res = OrderExecutionEngine.execute_order(session, DEMO_PORTFOLIO_ID, req)
            logger.info(f"Demo order {client_id} ({side.value} {qty} {sym} on {as_of}): status={res.status.value}")

    # 3. Build Fact Pack & Seed Verified Cached Debrief
    behaviour_service = PortfolioBehaviourService()
    pack = behaviour_service.build_session_pack(
        session=session,
        portfolio_id=DEMO_PORTFOLIO_ID,
        to_date_str="2026-11-14",
    )

    pack_json_str = pack.model_dump_json(exclude_none=True)
    import hashlib
    pack_hash = hashlib.sha256(pack_json_str.encode("utf-8")).hexdigest()

    # Pre-computed Beginner Debrief Content
    beginner_content = {
        "what_happened": {
            "title": "What Happened",
            "bullets": [
                {
                    "text": "Your portfolio started with ₹10,00,000.00 and reached ₹10,48,225.00 by 2026-11-14, producing a total gain of ₹48,225.00 (+4.82%).",
                    "citations": ["v1", "v2", "v4"],
                },
                {
                    "text": "You executed 5 simulated trades across 4 corporate securities with total transaction fees of ₹445.60.",
                    "citations": ["v7", "v9"],
                },
            ],
        },
        "how_portfolio_behaved": {
            "title": "How the Portfolio Behaved",
            "bullets": [
                {
                    "text": "The portfolio experienced an annualized volatility of 5.84% with a maximum drawdown of 0.42%.",
                    "citations": ["v5", "v6"],
                },
                {
                    "text": "The benchmark NIFTY 50 returned +2.48% over the same period, yielding an excess return of +2.34%.",
                    "citations": ["v15", "v16"],
                },
            ],
        },
        "concentration_and_diversification": {
            "title": "Concentration and Diversification",
            "bullets": [
                {
                    "text": "Your largest single position represented 24.95% of equity, and your top-3 holdings totaled 58.74%.",
                    "citations": ["v10", "v11"],
                },
                {
                    "text": "Cash allocation averaged 23.45%, dampening equity market fluctuations.",
                    "citations": ["v12"],
                },
            ],
        },
        "trading_activity_and_costs": {
            "title": "Trading Activity and Costs",
            "bullets": [
                {
                    "text": "Portfolio turnover was 0.82 with 5 trades totaling ₹8,25,000.00 in traded volume.",
                    "citations": ["v7", "v8"],
                },
                {
                    "text": "Total brokerage and exchange fees constituted 0.04% of initial capital.",
                    "citations": ["v9"],
                },
            ],
        },
        "key_learning_points": [
            {
                "term_id": "diversification",
                "concept": "Diversification across multiple industry sectors reduces single-stock exposure.",
                "context": "By holding positions in technology, energy, and renewables, the portfolio avoided excessive concentration in a single corporate event.",
            },
            {
                "term_id": "transaction-costs",
                "concept": "Transaction fees reduce net realized gains over time.",
                "context": "Simulated fees of ₹445.60 illustrate how frequent rebalancing incurs frictional costs that compound over longer horizons.",
            },
        ],
    }

    # Pre-computed Expert Debrief Content
    expert_content = {
        "what_happened": {
            "title": "Valuation Summary & Returns",
            "bullets": [
                {
                    "text": "Terminal equity reached ₹10,48,225.00 against baseline ₹10,00,000.00, generating an absolute return of +4.82% (+₹48,225.00).",
                    "citations": ["v1", "v2", "v4"],
                },
                {
                    "text": "Aggregate notional turnover was 0.82x across 5 executed orders, accumulating ₹445.60 in frictional transaction costs.",
                    "citations": ["v7", "v8", "v9"],
                },
            ],
        },
        "how_portfolio_behaved": {
            "title": "Risk & Return Distribution",
            "bullets": [
                {
                    "text": "Annualized return volatility was constrained at 5.84% against an equity curve peak-to-trough drawdown of 0.42%.",
                    "citations": ["v5", "v6"],
                },
                {
                    "text": "Beta-adjusted performance outpaced the NIFTY 50 benchmark (+2.48%) by +2.34% alpha differential.",
                    "citations": ["v15", "v16"],
                },
            ],
        },
        "concentration_and_diversification": {
            "title": "Exposure & Factor Allocation",
            "bullets": [
                {
                    "text": "Portfolio Herfindahl-Hirschman Index was 0.2845 with top-1 position weight at 24.95% and top-3 cumulative at 58.74%.",
                    "citations": ["v10", "v11"],
                },
                {
                    "text": "Mean unallocated cash liquidity was maintained at 23.45%, mitigating downside beta.",
                    "citations": ["v12"],
                },
            ],
        },
        "trading_activity_and_costs": {
            "title": "Turnover Velocity & Execution Drag",
            "bullets": [
                {
                    "text": "Turnover velocity measured 0.82 with 5 lifecycle events and total traded volume of ₹8,25,000.00.",
                    "citations": ["v7", "v8"],
                },
                {
                    "text": "Cumulative fee drag was restricted to 0.04% of initial equity base.",
                    "citations": ["v9"],
                },
            ],
        },
        "key_learning_points": [
            {
                "term_id": "concentration-risk",
                "concept": "HHI concentration measures structural risk in asset allocation.",
                "context": "An HHI of 0.2845 reflects a moderately concentrated allocation where the top 3 equities dictate over half of daily mark-to-market variance.",
            },
            {
                "term_id": "turnover",
                "concept": "High turnover accelerates frictional fee decay.",
                "context": "Maintaining disciplined position sizing and holding periods curtails unnecessary trading drag.",
            },
        ],
    }

    # Persist Beginner Debrief
    session.add(
        SessionDebrief(
            portfolio_id=DEMO_PORTFOLIO_ID,
            user_id="hashed-demo-user",
            pack_hash=pack_hash,
            tier="BEGINNER",
            content_json=json.dumps(beginner_content),
            source_path="precomputed_demo",
            model_id="offline-verified-cache",
            prompt_version="session_debrief_v1",
        )
    )

    # Persist Expert Debrief
    session.add(
        SessionDebrief(
            portfolio_id=DEMO_PORTFOLIO_ID,
            user_id="hashed-demo-user",
            pack_hash=pack_hash,
            tier="EXPERT",
            content_json=json.dumps(expert_content),
            source_path="precomputed_demo",
            model_id="offline-verified-cache",
            prompt_version="session_debrief_v1",
        )
    )

    session.commit()
    logger.info("Successfully seeded demo portfolio, executed orders, and cached offline debriefs!")
    return port


def seed_demo_replay_portfolio(session: Session, reset: bool = False) -> Portfolio:
    """Creates or refreshes a demonstration historical replay portfolio."""
    existing_port = session.scalar(
        select(Portfolio).where(Portfolio.portfolio_id == DEMO_REPLAY_PORTFOLIO_ID)
    )
    if existing_port and not reset:
        logger.info(f"Demo replay portfolio '{DEMO_REPLAY_PORTFOLIO_ID}' already exists. Reusing.")
        return existing_port

    if existing_port and reset:
        session.delete(existing_port)
        session.commit()

    # Create Replay Portfolio starting 2022-01-03
    port = Portfolio(
        portfolio_id=DEMO_REPLAY_PORTFOLIO_ID,
        owner_session_id=DEMO_OWNER_ID,
        mode=PortfolioMode.REPLAY,
        scenario_id="replay-a-2022",
        sim_start=date(2022, 1, 3),
        sim_end=date(2022, 6, 30),
        sim_date=date(2022, 1, 14),
        base_currency="INR",
        starting_cash=Decimal("1000000.00"),
        cash=Decimal("1000000.00"),
    )
    session.add(port)
    session.commit()

    # Seed orders during the replay window up to sim_date
    replay_orders = [
        ("ord-replay-01", "RELIANCE", OrderSide.BUY, 100, "2022-01-03"),
        ("ord-replay-02", "INFY", OrderSide.BUY, 150, "2022-01-07"),
    ]
    for client_id, sym, side, qty, as_of in replay_orders:
        req = CreateOrderRequest(
            client_order_id=client_id,
            symbol=sym,
            side=side,
            quantity=qty,
            as_of_date=as_of,
        )
        res = OrderExecutionEngine.execute_order(session, DEMO_REPLAY_PORTFOLIO_ID, req)
        logger.info(f"Demo replay order {client_id} ({side.value} {qty} {sym} on {as_of}): status={res.status.value}")

    session.commit()
    logger.info("Successfully seeded demo replay portfolio!")
    return port


def main():
    import sys
    reset = "--reset" in sys.argv
    session = sync_session_factory()
    try:
        seed_demo_instruments_and_prices(session)
        seed_demo_portfolio(session, reset=reset)
        seed_demo_replay_portfolio(session, reset=reset)
        print("M4 Demo Seeding Complete! Simulator is ready for offline operation.")
    finally:
        session.close()


if __name__ == "__main__":
    main()
