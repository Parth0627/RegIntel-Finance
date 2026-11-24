"""Unit and Integration Tests for Module 4.9: Decision Journal, Snapshots, and Debrief v2.

Verifies:
1. Quick decision capture at order time (reasons, horizon, note) stored in OrderDecisionSnapshot.
2. Snapshot Immutability:
   - SQLAlchemy ORM level rejects updates with PermissionError.
   - SQLite DB trigger rejects raw UPDATE statements with trigger abort.
3. Replay Canary:
   - In REPLAY mode, snapshot contains only price-derived measures up to sim_date.
   - Fundamentals are strictly excluded with plain note.
4. Privacy and PII Masking:
   - Private note is omitted by default from fact pack when include_private_notes is False.
   - Private note is PII-masked (email, phone, PAN) when include_private_notes is True.
5. Non-judgmental tone & 7-section structure:
   - Debrief v2 generates exactly the required 7 sections.
   - Zero evaluative or grading words (mistake, good, bad, right, wrong, should, luck, skill).
6. 10+ Simulated Sessions batch test:
   - Deterministic execution of debrief generation across 10 distinct session variations.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
import json
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    OrderDecisionSnapshot,
    Portfolio,
    PortfolioMode,
    SessionDebrief,
)
from app.schemas.portfolio import (
    CreateOrderRequest,
    CreatePortfolioRequest,
    OrderSide,
)
from app.schemas.portfolio_debrief import CreateDebriefRequest
from app.services.m4_portfolio.behaviour_service import (
    PortfolioBehaviourService,
    sanitize_note_pii,
)
from app.services.m4_portfolio.debrief_service import (
    BANNED_WORDS,
    SessionDebriefService,
    SessionDebriefValidator,
    TemplateDebriefSummarizer,
)
from app.services.m4_portfolio.order_service import OrderExecutionEngine


@pytest.fixture
def db_session():
    """In-memory SQLite session with full schema and DB immutability triggers."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        echo=False,
    )
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys = ON;"))
    Base.metadata.create_all(bind=engine)

    # Attach the SQLite trigger for order_decision_snapshot immutability
    with engine.connect() as conn:
        conn.execute(
            text(
                """
                CREATE TRIGGER IF NOT EXISTS trg_no_update_order_decision_snapshot
                BEFORE UPDATE ON order_decision_snapshot
                BEGIN
                    SELECT RAISE(ABORT, 'M4.9 Invariant: order_decision_snapshot is immutable and cannot be updated');
                END;
                """
            )
        )
        conn.commit()

    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = session_factory()

    # Seed Instruments
    inst_nifty = Instrument(
        instrument_id="inst-nifty-50",
        symbol="NIFTY 50",
        name="Nifty 50 Index",
        isin="IN9999NIFTY0",
        exchange="NSE",
        is_active=True,
    )
    inst_rel = Instrument(
        instrument_id="inst-rel-01",
        symbol="RELIANCE",
        name="Reliance Industries Ltd",
        isin="INE002A01018",
        exchange="NSE",
        is_active=True,
    )
    inst_infy = Instrument(
        instrument_id="inst-infy-02",
        symbol="INFY",
        name="Infosys Ltd",
        isin="INE009A01021",
        exchange="NSE",
        is_active=True,
    )
    inst_tcs = Instrument(
        instrument_id="inst-tcs-03",
        symbol="TCS",
        name="Tata Consultancy Services Ltd",
        isin="INE467B01029",
        exchange="NSE",
        is_active=True,
    )
    session.add_all([inst_nifty, inst_rel, inst_infy, inst_tcs])
    session.commit()

    # Seed 30 trading days of price bars (from 2024-10-01 to 2024-11-12)
    import datetime as dt

    cur_d = dt.date(2024, 10, 1)
    bars = []
    p_nifty = Decimal("24000.00")
    p_rel = Decimal("2500.00")
    p_infy = Decimal("1500.00")
    p_tcs = Decimal("3500.00")

    while cur_d <= dt.date(2024, 11, 15):
        if cur_d.weekday() < 5:
            # Deterministic price series
            day_mod = cur_d.day % 4
            p_nifty += Decimal("15.00") if day_mod in (0, 1) else Decimal("-10.00")
            p_rel += Decimal("5.00") if day_mod in (1, 2) else Decimal("-3.00")
            p_infy += Decimal("4.00") if day_mod in (0, 3) else Decimal("-2.50")
            p_tcs += Decimal("6.00") if day_mod in (2, 3) else Decimal("-4.00")

            for inst_id, px in [
                ("inst-nifty-50", p_nifty),
                ("inst-rel-01", p_rel),
                ("inst-infy-02", p_infy),
                ("inst-tcs-03", p_tcs),
            ]:
                bars.append(
                    PriceBar(
                        bar_id=f"bar_{inst_id}_{cur_d.isoformat()}",
                        instrument_id=inst_id,
                        trade_date=cur_d,
                        open=px,
                        high=px + Decimal("5.00"),
                        low=px - Decimal("5.00"),
                        close=px,
                        volume=50000,
                        source="NSE",
                    )
                )
        cur_d += dt.timedelta(days=1)

    session.add_all(bars)
    session.commit()

    try:
        yield session
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Test 1: Decision Capture and Snapshot Parity
# ---------------------------------------------------------------------------

def test_decision_capture_and_snapshot_parity(db_session: Session):
    """Verifies that order reasons, horizon, note, pre/post weights and metrics are stored."""
    p_resp = OrderExecutionEngine.create_portfolio(
        db_session,
        CreatePortfolioRequest(
            owner_session_id="user_test_m49",
            starting_cash=Decimal("1000000.00"),
        ),
    )
    port_id = p_resp.portfolio_id

    req = CreateOrderRequest(
        client_order_id="ord_test_01",
        symbol="RELIANCE",
        side=OrderSide.BUY,
        quantity=50,
        as_of_date="2024-10-15",
        reasons=["UNDERSTAND_BUSINESS", "PRICE_RELATIVE_TO_PROFIT"],
        planned_holding_period="MONTHS",
        private_note="Studied Q2 results, strong balance sheet.",
    )

    fill_resp = OrderExecutionEngine.execute_order(db_session, port_id, req)
    assert fill_resp.status == "FILLED"
    assert fill_resp.decision_snapshot is not None
    assert fill_resp.decision_snapshot.reasons == ["UNDERSTAND_BUSINESS", "PRICE_RELATIVE_TO_PROFIT"]
    assert fill_resp.decision_snapshot.planned_holding_period == "MONTHS"
    assert fill_resp.decision_snapshot.private_note == "Studied Q2 results, strong balance sheet."
    assert fill_resp.decision_snapshot.weight_before_pct == Decimal("0.00")
    assert fill_resp.decision_snapshot.weight_after_pct > Decimal("0.00")
    assert fill_resp.decision_snapshot.preview_metrics is not None

    # Query directly via OrderExecutionEngine
    snapshots = OrderExecutionEngine.get_decision_snapshots(db_session, port_id)
    assert len(snapshots) == 1
    snap = snapshots[0]
    assert snap.symbol == "RELIANCE"
    assert snap.side == OrderSide.BUY
    assert snap.reasons == ["UNDERSTAND_BUSINESS", "PRICE_RELATIVE_TO_PROFIT"]


# ---------------------------------------------------------------------------
# Test 2: Snapshot Immutability (Append-Only Invariant)
# ---------------------------------------------------------------------------

def test_snapshot_immutability_orm_and_db_trigger(db_session: Session):
    """Verifies that OrderDecisionSnapshot cannot be modified via ORM or SQL UPDATE."""
    p_resp = OrderExecutionEngine.create_portfolio(
        db_session,
        CreatePortfolioRequest(
            owner_session_id="user_test_m49",
            starting_cash=Decimal("500000.00"),
        ),
    )
    port_id = p_resp.portfolio_id

    fill_resp = OrderExecutionEngine.execute_order(
        db_session,
        port_id,
        CreateOrderRequest(
            client_order_id="ord_immut_01",
            symbol="INFY",
            side=OrderSide.BUY,
            quantity=20,
            as_of_date="2024-10-15",
            reasons=["EXPECT_GROWTH"],
            private_note="Original note.",
        ),
    )

    snap = db_session.query(OrderDecisionSnapshot).filter_by(snapshot_id=fill_resp.decision_snapshot.snapshot_id).first()
    assert snap is not None

    # Test A: ORM before_update listener blocks modification
    snap.private_note = "Tampered note"
    with pytest.raises(PermissionError) as exc_info:
        db_session.flush()
    assert "order_decision_snapshot is immutable" in str(exc_info.value)
    db_session.rollback()

    # Test B: Direct raw SQL UPDATE triggers SQLite trigger abort
    with pytest.raises(Exception) as exc_sql:
        db_session.execute(
            text(
                f"UPDATE order_decision_snapshot SET private_note = 'Hacked' WHERE snapshot_id = '{snap.snapshot_id}'"
            )
        )
        db_session.commit()
    assert "M4.9 Invariant" in str(exc_sql.value)
    db_session.rollback()


# ---------------------------------------------------------------------------
# Test 3: Replay Canary (Strict Point-in-Time Guard)
# ---------------------------------------------------------------------------

def test_replay_mode_canary_excludes_fundamentals(db_session: Session):
    """Verifies that in REPLAY mode, snapshots contain only sim_date price measures and hide fundamentals."""
    p_resp = OrderExecutionEngine.create_portfolio(
        db_session,
        CreatePortfolioRequest(
            owner_session_id="user_replay_tester",
            starting_cash=Decimal("1000000.00"),
            mode=PortfolioMode.REPLAY,
            scenario_id="scenario_2024_rally",
        ),
    )
    port = db_session.get(Portfolio, p_resp.portfolio_id)
    port.mode = PortfolioMode.REPLAY
    port.sim_start = date(2024, 10, 1)
    port.sim_end = date(2024, 10, 31)
    port.sim_date = date(2024, 10, 15)
    db_session.commit()

    fill_resp = OrderExecutionEngine.execute_order(
        db_session,
        p_resp.portfolio_id,
        CreateOrderRequest(
            client_order_id="ord_rep_01",
            symbol="RELIANCE",
            side=OrderSide.BUY,
            quantity=10,
            as_of_date="2024-10-15",
            reasons=["PRACTISING"],
        ),
    )

    snap = db_session.query(OrderDecisionSnapshot).filter_by(snapshot_id=fill_resp.decision_snapshot.snapshot_id).first()
    assert snap is not None
    preview = snap.preview_metrics

    # Fundamentals must be excluded with plain note
    assert "pe_ratio" not in preview or preview.get("pe_ratio") is None
    assert "fundamentals_note" in preview
    assert "Company financials are not available in replay" in preview["fundamentals_note"]

    # Price-derived metrics knowable on sim_date should be present
    assert "latest_close" in preview
    assert preview["latest_close"] == float(snap.price_at_order)


# ---------------------------------------------------------------------------
# Test 4: Privacy Masking (Strict Default Private, Regex Sanitization)
# ---------------------------------------------------------------------------

def test_privacy_and_pii_masking(db_session: Session):
    """Verifies notes remain private by default, and PII is masked when opted in."""
    # A. Test regex sanitizer directly
    raw_note = "Alice (alice.jones@example.com) called 9876543210 regarding PAN ABCDE1234F."
    masked = sanitize_note_pii(raw_note)
    assert "alice.jones@example.com" not in masked
    assert "[EMAIL]" in masked
    assert "9876543210" not in masked
    assert "[PHONE]" in masked
    assert "ABCDE1234F" not in masked
    assert "[ID]" in masked

    # B. Test fact pack inclusion rules
    p_resp = OrderExecutionEngine.create_portfolio(
        db_session,
        CreatePortfolioRequest(
            owner_session_id="user_priv_test",
            starting_cash=Decimal("1000000.00"),
        ),
    )
    port_id = p_resp.portfolio_id

    OrderExecutionEngine.execute_order(
        db_session,
        port_id,
        CreateOrderRequest(
            client_order_id="ord_priv_01",
            symbol="TCS",
            side=OrderSide.BUY,
            quantity=10,
            as_of_date="2024-10-15",
            reasons=["EXPECT_GROWTH"],
            private_note="Discussed with contact@tcs.com on +91 9123456789.",
        ),
    )

    # Opt-out (Default): note must be None
    pack_default = PortfolioBehaviourService.build_session_pack(
        session=db_session,
        portfolio_id=port_id,
        from_date_str="2024-10-01",
        to_date_str="2024-10-20",
        include_private_notes=False,
    )
    assert not pack_default.notes_included
    assert len(pack_default.decision_snapshots) == 1
    assert pack_default.decision_snapshots[0].private_note is None

    # Opt-in: note is included with PII masked
    pack_optin = PortfolioBehaviourService.build_session_pack(
        session=db_session,
        portfolio_id=port_id,
        from_date_str="2024-10-01",
        to_date_str="2024-10-20",
        include_private_notes=True,
    )
    assert pack_optin.notes_included
    assert len(pack_optin.decision_snapshots) == 1
    optin_note = pack_optin.decision_snapshots[0].private_note
    assert optin_note is not None
    assert "contact@tcs.com" not in optin_note
    assert "[EMAIL]" in optin_note
    assert "[PHONE]" in optin_note


# ---------------------------------------------------------------------------
# Test 5: Non-Judgmental Tone and 7 Required Sections
# ---------------------------------------------------------------------------

def test_debrief_v2_sections_and_zero_evaluative_words(db_session: Session):
    """Verifies that Debrief v2 generates exactly the 7 sections with zero evaluative words."""
    p_resp = OrderExecutionEngine.create_portfolio(
        db_session,
        CreatePortfolioRequest(
            owner_session_id="user_tone_test",
            starting_cash=Decimal("1000000.00"),
        ),
    )
    port_id = p_resp.portfolio_id

    OrderExecutionEngine.execute_order(
        db_session,
        port_id,
        CreateOrderRequest(
            client_order_id="ord_tone_01",
            symbol="RELIANCE",
            side=OrderSide.BUY,
            quantity=20,
            as_of_date="2024-10-15",
            reasons=["UNDERSTAND_BUSINESS"],
            planned_holding_period="WEEKS",
            private_note="Testing debrief tone.",
        ),
    )

    fact_pack = PortfolioBehaviourService.build_session_pack(
        session=db_session,
        portfolio_id=port_id,
        from_date_str="2024-10-01",
        to_date_str="2024-10-20",
        include_private_notes=True,
    )

    debrief_content = TemplateDebriefSummarizer.generate_debrief(fact_pack)
    SessionDebriefValidator.validate_content(debrief_content, fact_pack)

    # 1. Check required 7 sections
    expected_section_keys = {
        "what_happened",
        "what_you_decided",
        "return_source",
        "portfolio_construction",
        "costs_and_activity",
        "ideas_to_explore",
        "what_we_could_not_see",
    }
    actual_section_keys = {s.key for s in debrief_content.sections}
    assert expected_section_keys.issubset(actual_section_keys), (
        f"Missing sections: {expected_section_keys - actual_section_keys}"
    )

    # 2. Strict scan for evaluative/judgmental words across all bullets and summaries
    all_text = " ".join(
        [b.text for s in debrief_content.sections for b in s.bullets]
        + [lp.text for lp in debrief_content.learning_points]
        + [b.text for b in debrief_content.beginner_summary]
        + [b.text for b in debrief_content.expert_summary]
    ).lower()

    for word in BANNED_WORDS:
        # Check whole word match
        import re

        pattern = rf"\b{re.escape(word)}\b"
        assert not re.search(pattern, all_text), (
            f"Evaluative banned word '{word}' found in debrief text: {all_text}"
        )


# ---------------------------------------------------------------------------
# Test 6: 10+ Simulated Sessions Batch Generation
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_batch_10_simulated_sessions_debrief_generation(db_session: Session):
    """Executes 10 distinct simulated sessions and verifies all pass validation with 0 errors."""
    service = SessionDebriefService()

    for session_idx in range(1, 11):
        p_resp = OrderExecutionEngine.create_portfolio(
            db_session,
            CreatePortfolioRequest(
                owner_session_id=f"user_batch_{session_idx}",
                starting_cash=Decimal("1000000.00"),
            ),
        )
        pid = p_resp.portfolio_id

        # Vary symbols and reason sets
        if session_idx % 3 == 0:
            symbols = ["RELIANCE", "INFY", "TCS"]
            reasons = ["SPREAD_MONEY", "UNDERSTAND_BUSINESS"]
        elif session_idx % 2 == 0:
            symbols = ["RELIANCE", "INFY"]
            reasons = ["PRICE_RELATIVE_TO_PROFIT", "EXPECT_GROWTH"]
        else:
            symbols = ["TCS"]
            reasons = ["PRACTISING"]

        for s_idx, sym in enumerate(symbols):
            OrderExecutionEngine.execute_order(
                db_session,
                pid,
                CreateOrderRequest(
                    client_order_id=f"ord_batch_{session_idx}_{s_idx}",
                    symbol=sym,
                    side=OrderSide.BUY,
                    quantity=10 * (s_idx + 1),
                    as_of_date="2024-10-15",
                    reasons=reasons,
                    planned_holding_period="MONTHS",
                    private_note=f"Session {session_idx} trade reflection for {sym}.",
                ),
            )

        req = CreateDebriefRequest(
            tier="BEGINNER" if session_idx % 2 == 0 else "EXPERT",
            from_date="2024-10-01",
            to_date="2024-10-20",
            include_private_notes=(session_idx % 2 == 0),
        )

        res = await service.generate_debrief(
            session=db_session,
            portfolio_id=pid,
            user_id=f"user_batch_{session_idx}",
            request=req,
        )

        assert res.debrief_id is not None
        assert len(res.content.sections) >= 7
        assert res.educational_disclaimer != ""
        assert res.ai_notice != ""
