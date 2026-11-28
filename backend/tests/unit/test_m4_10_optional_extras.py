"""
Unit and Integration Tests for Module 4.10: Optional Extras.
Verifies:
1. Practice Goals Library: factual checklists evaluated deterministically with zero advice, points, or scores.
2. Hindsight Stress View: replay across historical windows with mandatory disclaimer and missing-data guards.
3. Teacher / Self-Review Export: clean printable HTML summary with decisions journal and SEBI disclaimers.
4. Feature Flags: endpoints honor settings toggles and return 403 when disabled.
5. Owner-Only Security: strict authorization checks reject non-owners.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.base import Base
from app.main import app
from tests.conftest import user_auth_headers
from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    OrderDecisionSnapshot,
    Portfolio,
    PortfolioMode,
)
from app.schemas.portfolio import CreateOrderRequest, OrderSide
from app.services.m4_portfolio.goals_service import PracticeGoalsService
from app.services.m4_portfolio.order_service import OrderExecutionEngine
from app.services.m4_portfolio.report_service import TeacherExportService
from app.services.m4_portfolio.stress_service import HindsightStressService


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

    # Seed Instruments across multiple sectors
    inst_nifty = Instrument(
        instrument_id="inst-nifty-50",
        symbol="NIFTY 50",
        name="Nifty 50 Index",
        isin="IN9999NIFTY0",
        exchange="NSE",
        sector="Indices",
        is_active=True,
    )
    inst_rel = Instrument(
        instrument_id="inst-rel-01",
        symbol="RELIANCE",
        name="Reliance Industries Ltd",
        isin="INE002A01018",
        exchange="NSE",
        sector="Energy",
        is_active=True,
    )
    inst_infy = Instrument(
        instrument_id="inst-infy-02",
        symbol="INFY",
        name="Infosys Ltd",
        isin="INE009A01021",
        exchange="NSE",
        sector="Information Technology",
        is_active=True,
    )
    inst_hdfc = Instrument(
        instrument_id="inst-hdfc-03",
        symbol="HDFCBANK",
        name="HDFC Bank Ltd",
        isin="INE040A01034",
        exchange="NSE",
        sector="Financial Services",
        is_active=True,
    )
    session.add_all([inst_nifty, inst_rel, inst_infy, inst_hdfc])

    # Seed Price Bars
    sim_dt = date(2024, 10, 15)
    bars = [
        PriceBar(instrument_id=inst_nifty.instrument_id, trade_date=sim_dt, open=Decimal("25000.00"), high=Decimal("25100.00"), low=Decimal("24900.00"), close=Decimal("25050.00"), volume=100000, source="test", adjusted=True),
        PriceBar(instrument_id=inst_rel.instrument_id, trade_date=sim_dt, open=Decimal("2900.00"), high=Decimal("2950.00"), low=Decimal("2880.00"), close=Decimal("2920.00"), volume=50000, source="test", adjusted=True),
        PriceBar(instrument_id=inst_infy.instrument_id, trade_date=sim_dt, open=Decimal("1800.00"), high=Decimal("1825.00"), low=Decimal("1790.00"), close=Decimal("1810.00"), volume=60000, source="test", adjusted=True),
        PriceBar(instrument_id=inst_hdfc.instrument_id, trade_date=sim_dt, open=Decimal("1650.00"), high=Decimal("1670.00"), low=Decimal("1640.00"), close=Decimal("1660.00"), volume=70000, source="test", adjusted=True),
        # Historical Stress 2020 window
        PriceBar(instrument_id=inst_nifty.instrument_id, trade_date=date(2020, 2, 19), open=Decimal("12100.00"), high=Decimal("12150.00"), low=Decimal("12080.00"), close=Decimal("12125.00"), volume=100000, source="test", adjusted=True),
        PriceBar(instrument_id=inst_nifty.instrument_id, trade_date=date(2020, 3, 23), open=Decimal("8000.00"), high=Decimal("8100.00"), low=Decimal("7550.00"), close=Decimal("7610.00"), volume=200000, source="test", adjusted=True),
        PriceBar(instrument_id=inst_rel.instrument_id, trade_date=date(2020, 2, 19), open=Decimal("1450.00"), high=Decimal("1470.00"), low=Decimal("1440.00"), close=Decimal("1460.00"), volume=50000, source="test", adjusted=True),
        PriceBar(instrument_id=inst_rel.instrument_id, trade_date=date(2020, 3, 23), open=Decimal("900.00"), high=Decimal("920.00"), low=Decimal("875.00"), close=Decimal("884.00"), volume=80000, source="test", adjusted=True),
        PriceBar(instrument_id=inst_infy.instrument_id, trade_date=date(2020, 2, 19), open=Decimal("780.00"), high=Decimal("790.00"), low=Decimal("775.00"), close=Decimal("785.00"), volume=60000, source="test", adjusted=True),
        PriceBar(instrument_id=inst_infy.instrument_id, trade_date=date(2020, 3, 23), open=Decimal("530.00"), high=Decimal("540.00"), low=Decimal("510.00"), close=Decimal("525.00"), volume=90000, source="test", adjusted=True),
    ]
    session.add_all(bars)
    session.commit()

    try:
        yield session
    finally:
        session.close()


def test_practice_goals_evaluation_cash_and_diversified(db_session: Session):
    """Test practice goals evaluated factually across empty and multi-holding portfolios."""
    # 1. New Portfolio (100% Cash)
    p = Portfolio(
        portfolio_id="port-extra-01",
        owner_session_id="owner-session-123",
        starting_cash=Decimal("1000000.00"),
        cash=Decimal("1000000.00"),
        mode=PortfolioMode.LIVE_PRACTICE,
    )
    db_session.add(p)
    db_session.commit()

    resp1 = PracticeGoalsService.evaluate_goals(db_session, "port-extra-01")
    assert resp1.portfolio_id == "port-extra-01"
    assert len(resp1.goals) == 4

    goals_by_id = {g.id: g for g in resp1.goals}
    # Initial state assertions
    assert goals_by_id["sector_diversification"].status == "NOT_MET"
    assert goals_by_id["single_stock_cap"].status == "IN_PROGRESS"
    assert goals_by_id["cash_cushion"].status == "MET"
    assert goals_by_id["cost_discipline"].status == "MET"

    # Non-judgmental check: no praise, critique, or grading words
    banned = ["great job", "congratulations", "poor", "bad", "score", "badge", "streak", "points"]
    for g in resp1.goals:
        for b in banned:
            assert b not in g.explanation.lower()

    # 2. Buy positions in 3 sectors
    sim_dt = date(2024, 10, 15)
    OrderExecutionEngine.execute_order(
        session=db_session,
        portfolio_id="port-extra-01",
        req=CreateOrderRequest(
            client_order_id="ord-rel-01",
            as_of_date=sim_dt.isoformat(),
            symbol="RELIANCE",
            side=OrderSide.BUY,
            quantity=50,
            order_type="MARKET",
            idempotency_key="buy-rel-01",
        ),
    )
    OrderExecutionEngine.execute_order(
        session=db_session,
        portfolio_id="port-extra-01",
        req=CreateOrderRequest(
            client_order_id="ord-infy-01",
            as_of_date=sim_dt.isoformat(),
            symbol="INFY",
            side=OrderSide.BUY,
            quantity=50,
            order_type="MARKET",
            idempotency_key="buy-infy-01",
        ),
    )
    OrderExecutionEngine.execute_order(
        session=db_session,
        portfolio_id="port-extra-01",
        req=CreateOrderRequest(
            client_order_id="ord-hdfc-01",
            as_of_date=sim_dt.isoformat(),
            symbol="HDFCBANK",
            side=OrderSide.BUY,
            quantity=50,
            order_type="MARKET",
            idempotency_key="buy-hdfc-01",
        ),
    )
    db_session.commit()

    resp2 = PracticeGoalsService.evaluate_goals(db_session, "port-extra-01")
    g2_by_id = {g.id: g for g in resp2.goals}

    # Now has Energy, Information Technology, Financial Services -> 3 sectors!
    assert g2_by_id["sector_diversification"].status == "MET"
    assert "3 distinct sector(s)" in g2_by_id["sector_diversification"].explanation
    assert g2_by_id["single_stock_cap"].status == "MET"
    assert g2_by_id["cash_cushion"].status == "MET"
    assert g2_by_id["cost_discipline"].status == "MET"


def test_hindsight_stress_evaluation(db_session: Session):
    """Test hindsight stress replay across historical windows with complete and missing data."""
    p = Portfolio(
        portfolio_id="port-stress-01",
        owner_session_id="owner-session-123",
        starting_cash=Decimal("1000000.00"),
        cash=Decimal("1000000.00"),
        mode=PortfolioMode.LIVE_PRACTICE,
    )
    db_session.add(p)
    db_session.commit()

    # Replay on 100% cash
    res_cash = HindsightStressService.evaluate_stress(db_session, "port-stress-01")
    assert "Looking back, not a forecast" in res_cash.disclaimer
    assert len(res_cash.scenarios) == 3
    # Cash preserved
    assert res_cash.scenarios[0].portfolio_return_pct == 0.0

    # Buy RELIANCE and INFY (which have 2020 price bars)
    sim_dt = date(2024, 10, 15)
    OrderExecutionEngine.execute_order(
        session=db_session,
        portfolio_id="port-stress-01",
        req=CreateOrderRequest(
            client_order_id="ord-rel-stress",
            as_of_date=sim_dt.isoformat(),
            symbol="RELIANCE",
            side=OrderSide.BUY,
            quantity=100,
            order_type="MARKET",
            idempotency_key="stress-rel-01",
        ),
    )
    OrderExecutionEngine.execute_order(
        session=db_session,
        portfolio_id="port-stress-01",
        req=CreateOrderRequest(
            client_order_id="ord-infy-stress",
            as_of_date=sim_dt.isoformat(),
            symbol="INFY",
            side=OrderSide.BUY,
            quantity=100,
            order_type="MARKET",
            idempotency_key="stress-infy-01",
        ),
    )
    db_session.commit()

    res_stocks = HindsightStressService.evaluate_stress(db_session, "port-stress-01")
    covid_scen = next(s for s in res_stocks.scenarios if s.scenario_id == "covid_crash_2020")
    assert covid_scen.data_completeness == "FULL_DATA"
    assert covid_scen.portfolio_return_pct is not None
    assert "During this period" in covid_scen.reading

    # Buy HDFCBANK (which has no 2020 price bars seeded)
    OrderExecutionEngine.execute_order(
        session=db_session,
        portfolio_id="port-stress-01",
        req=CreateOrderRequest(
            client_order_id="ord-hdfc-stress",
            as_of_date=sim_dt.isoformat(),
            symbol="HDFCBANK",
            side=OrderSide.BUY,
            quantity=100,
            order_type="MARKET",
            idempotency_key="stress-hdfc-01",
        ),
    )
    db_session.commit()

    res_missing = HindsightStressService.evaluate_stress(db_session, "port-stress-01")
    covid_missing = next(s for s in res_missing.scenarios if s.scenario_id == "covid_crash_2020")
    assert covid_missing.data_completeness == "INSUFFICIENT_DATA"
    assert "HDFCBANK" in covid_missing.missing_symbols
    assert "Incomplete historical price data" in covid_missing.reading


def test_teacher_export_service(db_session: Session):
    """Test teacher / self-review export generation with decision journal and SEBI disclaimers."""
    p = Portfolio(
        portfolio_id="port-export-01",
        owner_session_id="owner-session-123",
        starting_cash=Decimal("1000000.00"),
        cash=Decimal("1000000.00"),
        mode=PortfolioMode.LIVE_PRACTICE,
    )
    db_session.add(p)
    db_session.commit()

    sim_dt = date(2024, 10, 15)
    OrderExecutionEngine.execute_order(
        session=db_session,
        portfolio_id="port-export-01",
        req=CreateOrderRequest(
            client_order_id="ord-rel-export",
            as_of_date=sim_dt.isoformat(),
            symbol="RELIANCE",
            side=OrderSide.BUY,
            quantity=50,
            order_type="MARKET",
            idempotency_key="export-rel-01",
            reasons=["I expect growth", "Practising"],
            planned_holding_period="months",
            private_note="Private test rationale",
        ),
    )
    db_session.commit()

    report = TeacherExportService.generate_report(db_session, "port-export-01")
    assert report.portfolio_id == "port-export-01"
    assert "<!DOCTYPE html>" in report.html_content
    assert "Virtual Portfolio Practice Summary" in report.html_content
    assert "RELIANCE" in report.html_content
    assert "I expect growth" in report.html_content
    assert "SEBI (Research Analysts) Regulations, 2014" in report.html_content
    assert "@media print" in report.html_content


def test_api_feature_flags_and_owner_guards():
    """Test feature flags disable endpoints with HTTP 403 and verify owner security."""
    from sqlalchemy.pool import StaticPool

    from app.db.session import get_sync_db

    # Isolated in-memory database (this test used to write to the live database)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_sync():
        with factory() as session:
            yield session

    app.dependency_overrides[get_sync_db] = override_sync
    try:
        _run_feature_flag_checks()
    finally:
        app.dependency_overrides.pop(get_sync_db, None)
        engine.dispose()


def _run_feature_flag_checks():
    client = TestClient(app)

    # 1. Create a portfolio via API as a signed-in user
    res_create = client.post(
        "/v1/portfolios",
        json={"starting_cash": 1000000.0, "mode": "LIVE_PRACTICE"},
        headers=user_auth_headers("test-owner-789"),
    )
    assert res_create.status_code in [200, 201]
    p_data = res_create.json()["data"]
    p_id = p_data["portfolio_id"]

    # 2. Access with matching owner session
    owner_headers = user_auth_headers("test-owner-789")
    res_goals = client.get(f"/v1/portfolios/{p_id}/goals", headers=owner_headers)
    assert res_goals.status_code == 200
    assert "goals" in res_goals.json()["data"]

    res_stress = client.get(f"/v1/portfolios/{p_id}/stress-test", headers=owner_headers)
    assert res_stress.status_code == 200
    assert "scenarios" in res_stress.json()["data"]

    res_report_json = client.get(f"/v1/portfolios/{p_id}/report", headers=owner_headers)
    assert res_report_json.status_code == 200
    assert "html_content" in res_report_json.json()["data"]

    res_report_html = client.get(f"/v1/portfolios/{p_id}/report?format=html", headers=owner_headers)
    assert res_report_html.status_code == 200
    assert "<!DOCTYPE html>" in res_report_html.text

    # 3. Access with wrong owner session -> Rejected
    bad_headers = user_auth_headers("impostor-000")
    assert client.get(f"/v1/portfolios/{p_id}/goals", headers=bad_headers).status_code in [403, 404]
    assert client.get(f"/v1/portfolios/{p_id}/stress-test", headers=bad_headers).status_code in [403, 404]
    assert client.get(f"/v1/portfolios/{p_id}/report", headers=bad_headers).status_code in [403, 404]

    # 4. Feature flag disable tests
    settings = get_settings()
    orig_goals_flag = settings.FEATURE_PRACTICE_GOALS
    orig_stress_flag = settings.FEATURE_HINDSIGHT_STRESS
    orig_export_flag = settings.FEATURE_TEACHER_EXPORT

    try:
        # Disable goals
        settings.FEATURE_PRACTICE_GOALS = False
        r_dis_goals = client.get(f"/v1/portfolios/{p_id}/goals", headers=owner_headers)
        assert r_dis_goals.status_code == 403
        assert "FEATURE_PRACTICE_GOALS=False" in r_dis_goals.text

        # Disable stress
        settings.FEATURE_HINDSIGHT_STRESS = False
        r_dis_stress = client.get(f"/v1/portfolios/{p_id}/stress-test", headers=owner_headers)
        assert r_dis_stress.status_code == 403
        assert "FEATURE_HINDSIGHT_STRESS=False" in r_dis_stress.text

        # Disable export
        settings.FEATURE_TEACHER_EXPORT = False
        r_dis_export = client.get(f"/v1/portfolios/{p_id}/report", headers=owner_headers)
        assert r_dis_export.status_code == 403
        assert "FEATURE_TEACHER_EXPORT=False" in r_dis_export.text
    finally:
        settings.FEATURE_PRACTICE_GOALS = orig_goals_flag
        settings.FEATURE_HINDSIGHT_STRESS = orig_stress_flag
        settings.FEATURE_TEACHER_EXPORT = orig_export_flag
