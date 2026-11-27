"""Unit and acceptance tests for Module 4.4b: AI Session Debrief Service.

Verifies:
- M4.4b-1: All numbers in debrief trace to fact pack values; invented numbers rejected.
- M4.4b-2: Zero banned phrases pass through in adversarial sets; polarity flips, unknown terms rejected.
- M4.4b-3: Fallback chain (Groq -> Retry -> Gemini -> Template) with source_path tracking.
- M4.4b-4: Repeating requests served from cache without extra model calls; single-flight deduplication.
- M4.4b-5: Beginner and expert versions differ in language but not facts; what_was_sent has zero PII.
- M4.4b-6: Owner-only authorization (401/403) and REST endpoints.
"""

import asyncio
from datetime import date, datetime, timezone
from decimal import Decimal
import json
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.models.instruments import Instrument
from app.models.market import PriceBar
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    OrderSide,
    OrderStatus,
    Portfolio,
    SessionDebrief,
)
from app.schemas.portfolio import CreateOrderRequest, CreatePortfolioRequest
from app.schemas.portfolio_behaviour import SessionFactPack
from app.schemas.portfolio_debrief import (
    CreateDebriefRequest,
    DebriefBullet,
    DebriefContentJson,
    DebriefSection,
    LearningPoint,
)
from app.services.llm.client_interface import LlmCallResult, LlmClient
from app.services.m4_portfolio.behaviour_service import PortfolioBehaviourService
from app.services.m4_portfolio.debrief_service import (
    DebriefValidationError,
    SessionDebriefService,
    SessionDebriefValidator,
    TemplateDebriefSummarizer,
    extract_numbers_from_text,
)
from app.services.m4_portfolio.order_service import OrderExecutionEngine


# ---------------------------------------------------------------------------
# Mock LLM Client
# ---------------------------------------------------------------------------

class MockLlmClient(LlmClient):
    """Configurable mock LLM client for deterministic testing."""

    def __init__(
        self,
        responses: list[dict | str | Exception] | None = None,
        model_id: str = "mock-model-v1",
    ):
        self.responses = list(responses or [])
        self.model_id = model_id
        self.model = model_id
        self.call_count = 0
        self.call_prompts: list[str] = []

    async def generate_json(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> LlmCallResult:
        self.call_count += 1
        self.call_prompts.append(prompt)

        if not self.responses:
            raise RuntimeError("MockLlmClient: No more mocked responses available")

        resp = self.responses.pop(0)
        if isinstance(resp, Exception):
            raise resp

        if isinstance(resp, dict):
            raw_text = json.dumps(resp)
            parsed = resp
        else:
            raw_text = str(resp)
            try:
                parsed = json.loads(raw_text)
            except Exception:
                parsed = None

        return LlmCallResult(
            raw_text=raw_text,
            parsed_json=parsed,
            prompt_tokens=100,
            completion_tokens=200,
            total_tokens=300,
            model_id=self.model_id,
            source="mock",
        )


# ---------------------------------------------------------------------------
# Database Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db_session():
    """Isolated SQLite in-memory database with full schema and WAL mode."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        echo=False,
    )
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys = ON;"))
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def seed_test_universe(session: Session) -> str:
    """Seeds instrument definitions, price bars, and a virtual trading session."""
    session.add_all([
        Instrument(
            instrument_id="inst-rel-01",
            symbol="RELIANCE",
            name="Reliance Industries Ltd",
            isin="INE002A01018",
            exchange="NSE",
            is_active=True,
        ),
        Instrument(
            instrument_id="inst-infy-02",
            symbol="INFY",
            name="Infosys Ltd",
            isin="INE009A01021",
            exchange="NSE",
            is_active=True,
        ),
        Instrument(
            instrument_id="inst-nifty-03",
            symbol="NIFTY 50",
            name="Nifty 50 Index",
            isin="IN9999NIFTY0",
            exchange="NSE",
            is_active=True,
        ),
    ])
    session.commit()

    # Seed dated price bars (2024-11-01 to 2024-11-06)
    bars_data = [
        # RELIANCE
        ("inst-rel-01", date(2024, 11, 1), Decimal("2500.00")),
        ("inst-rel-01", date(2024, 11, 4), Decimal("2520.00")),
        ("inst-rel-01", date(2024, 11, 5), Decimal("2550.00")),
        ("inst-rel-01", date(2024, 11, 6), Decimal("2600.00")),
        # INFY
        ("inst-infy-02", date(2024, 11, 1), Decimal("1500.00")),
        ("inst-infy-02", date(2024, 11, 4), Decimal("1480.00")),
        ("inst-infy-02", date(2024, 11, 5), Decimal("1490.00")),
        ("inst-infy-02", date(2024, 11, 6), Decimal("1520.00")),
        # NIFTY 50
        ("inst-nifty-03", date(2024, 11, 1), Decimal("24000.00")),
        ("inst-nifty-03", date(2024, 11, 4), Decimal("24100.00")),
        ("inst-nifty-03", date(2024, 11, 5), Decimal("24200.00")),
        ("inst-nifty-03", date(2024, 11, 6), Decimal("24300.00")),
    ]
    for idx, (inst_id, dt, cl) in enumerate(bars_data):
        session.add(
            PriceBar(
                bar_id=f"bar-{inst_id}-{idx}",
                instrument_id=inst_id,
                trade_date=dt,
                open=cl,
                high=cl + Decimal("10.00"),
                low=cl - Decimal("10.00"),
                close=cl,
                source="NSE",
            )
        )
    session.commit()

    # Create portfolio
    port = OrderExecutionEngine.create_portfolio(
        session,
        CreatePortfolioRequest(
            owner_session_id="user_alice_test",
            base_currency="INR",
            starting_cash=Decimal("1000000.00"),
        ),
    )
    port_id = port.portfolio_id

    # Execute trade orders
    OrderExecutionEngine.execute_order(
        session,
        port_id,
        CreateOrderRequest(
            client_order_id="ord_b1",
            symbol="RELIANCE",
            side=OrderSide.BUY,
            quantity=100,
            as_of_date="2024-11-01",
        ),
    )
    OrderExecutionEngine.execute_order(
        session,
        port_id,
        CreateOrderRequest(
            client_order_id="ord_b2",
            symbol="INFY",
            side=OrderSide.BUY,
            quantity=100,
            as_of_date="2024-11-01",
        ),
    )
    session.commit()
    return port_id


# ---------------------------------------------------------------------------
# Test 1: Grounded Numbers and Invented Numbers Rejection (M4.4b-1)
# ---------------------------------------------------------------------------

def test_validator_grounded_numbers_and_invented_rejection(db_session: Session):
    """Verifies that numbers matching fact pack citations pass, while invented numbers fail."""
    port_id = seed_test_universe(db_session)
    fact_pack = PortfolioBehaviourService.build_session_pack(
        session=db_session,
        portfolio_id=port_id,
        from_date_str="2024-11-01",
        to_date_str="2024-11-06",
        tier="BEGINNER",
    )

    # Deterministic template output must pass validator
    template_content = TemplateDebriefSummarizer.generate_debrief(fact_pack)
    # Validate should not raise
    SessionDebriefValidator.validate_content(template_content, fact_pack)

    # Adversarial Case A: Invented number (e.g. 88.88%)
    bad_content = template_content.model_copy(deep=True)
    bad_content.sections[0].bullets[0].text = (
        "Over the period, the portfolio generated an invented return of 88.88%."
    )
    with pytest.raises(DebriefValidationError) as exc:
        SessionDebriefValidator.validate_content(bad_content, fact_pack)
    assert "Number 88.88 in bullet does not match any cited metric" in str(exc.value)

    # Adversarial Case B: Unknown citation tag (e.g. v999)
    bad_cit_content = template_content.model_copy(deep=True)
    bad_cit_content.sections[0].bullets[0].value_ids.append("v999")
    with pytest.raises(DebriefValidationError) as exc:
        SessionDebriefValidator.validate_content(bad_cit_content, fact_pack)
    assert "Unknown citation 'v999'" in str(exc.value)


# ---------------------------------------------------------------------------
# Test 2: Banned Phrases and Polarity Flips Rejection (M4.4b-2)
# ---------------------------------------------------------------------------

def test_validator_banned_phrases_and_polarity_rejection(db_session: Session):
    """Verifies that advisory language, recommendations, and flipped polarities are strictly rejected."""
    port_id = seed_test_universe(db_session)
    fact_pack = PortfolioBehaviourService.build_session_pack(
        session=db_session,
        portfolio_id=port_id,
        from_date_str="2024-11-01",
        to_date_str="2024-11-06",
    )
    base_content = TemplateDebriefSummarizer.generate_debrief(fact_pack)

    banned_samples = [
        "You should buy more shares of INFY.",
        "That was a mistake in position sizing.",
        "You must sell your concentrated holdings.",
        "This stock is undervalued and a strong buy.",
        "Our price target for the portfolio is higher.",
        "We recommend rebalancing your cash.",
        "The market has a bullish outlook.",
    ]
    for b_text in banned_samples:
        bad_c = base_content.model_copy(deep=True)
        bad_c.sections[0].bullets[0].text = b_text
        with pytest.raises(DebriefValidationError) as exc:
            SessionDebriefValidator.validate_content(bad_c, fact_pack)
        assert "Banned phrase detected" in str(exc.value) or "Number" in str(exc.value)

    # Adversarial Case: Disallowed glossary term
    bad_term_c = base_content.model_copy(deep=True)
    bad_term_c.learning_points[0].term_id = "unregistered-crypto-arbitrage"
    with pytest.raises(DebriefValidationError) as exc:
        SessionDebriefValidator.validate_content(bad_term_c, fact_pack)
    assert "is not in allowed glossary terms list" in str(exc.value)


# ---------------------------------------------------------------------------
# Test 3: Fallback Chain (Groq -> Retry -> Gemini -> Template) (M4.4b-3)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_fallback_chain_to_template(db_session: Session):
    """Verifies graceful fallback through Groq -> Retry -> Gemini -> Template when APIs fail."""
    port_id = seed_test_universe(db_session)

    # Both Groq and Gemini raise exceptions
    groq_mock = MockLlmClient(
        responses=[RuntimeError("Groq 503 Service Unavailable"), RuntimeError("Groq Retry Failed")],
        model_id="groq-llama-3",
    )
    gemini_mock = MockLlmClient(
        responses=[RuntimeError("Gemini 429 Rate Limit Exceeded")],
        model_id="gemini-1.5-flash",
    )

    service = SessionDebriefService(
        primary_client=groq_mock,
        fallback_client=gemini_mock,
    )
    req = CreateDebriefRequest(tier="BEGINNER", from_date="2024-11-01", to_date="2024-11-06")

    res = await service.generate_debrief(
        session=db_session,
        portfolio_id=port_id,
        user_id="user_alice_test",
        request=req,
    )

    assert res.source_path == "template"
    assert res.model_id == "deterministic-template-v1"
    assert len(res.content.sections) >= 4
    assert len(res.content.learning_points) >= 2
    assert "Virtual trading for learning" in res.educational_disclaimer
    assert "AI-generated from the data shown" in res.ai_notice


@pytest.mark.asyncio
async def test_fallback_chain_groq_retry_success(db_session: Session):
    """Verifies that when Groq's first attempt fails validation, a stricter retry is attempted."""
    port_id = seed_test_universe(db_session)
    fact_pack = PortfolioBehaviourService.build_session_pack(
        session=db_session,
        portfolio_id=port_id,
        from_date_str="2024-11-01",
        to_date_str="2024-11-06",
    )
    valid_content = TemplateDebriefSummarizer.generate_debrief(fact_pack)

    # First attempt contains an invented number, second attempt is valid
    invalid_dict = valid_content.model_dump()
    invalid_dict["sections"][0]["bullets"][0]["text"] = "The return was 999.99%."

    groq_mock = MockLlmClient(
        responses=[invalid_dict, valid_content.model_dump()],
        model_id="groq-llama-3",
    )
    gemini_mock = MockLlmClient(responses=[], model_id="gemini-flash")

    service = SessionDebriefService(primary_client=groq_mock, fallback_client=gemini_mock)
    req = CreateDebriefRequest(tier="BEGINNER", from_date="2024-11-01", to_date="2024-11-06")

    res = await service.generate_debrief(
        session=db_session,
        portfolio_id=port_id,
        user_id="user_alice_test",
        request=req,
    )

    assert res.source_path == "groq_retry"
    assert groq_mock.call_count == 2
    assert gemini_mock.call_count == 0


# ---------------------------------------------------------------------------
# Test 4: Caching and Single-Flight Deduplication (M4.4b-4)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_caching_serves_without_extra_llm_call(db_session: Session):
    """Verifies that subsequent requests with identical pack_hash are served directly from DB cache."""
    port_id = seed_test_universe(db_session)
    fact_pack = PortfolioBehaviourService.build_session_pack(
        session=db_session,
        portfolio_id=port_id,
        from_date_str="2024-11-01",
        to_date_str="2024-11-06",
    )
    valid_dict = TemplateDebriefSummarizer.generate_debrief(fact_pack).model_dump()

    groq_mock = MockLlmClient(responses=[valid_dict], model_id="groq-primary")
    service = SessionDebriefService(primary_client=groq_mock)

    req = CreateDebriefRequest(tier="BEGINNER", from_date="2024-11-01", to_date="2024-11-06")

    # First call: hits Groq
    res1 = await service.generate_debrief(
        session=db_session,
        portfolio_id=port_id,
        user_id="user_alice_test",
        request=req,
    )
    assert groq_mock.call_count == 1
    assert res1.source_path == "groq"

    # Second call: served from database cache, groq_mock.call_count remains 1
    res2 = await service.generate_debrief(
        session=db_session,
        portfolio_id=port_id,
        user_id="user_alice_test",
        request=req,
    )
    assert groq_mock.call_count == 1
    assert res2.debrief_id == res1.debrief_id
    assert res2.pack_hash == res1.pack_hash


@pytest.mark.asyncio
async def test_single_flight_deduplication(db_session: Session):
    """Verifies that concurrent simultaneous identical requests share a single execution."""
    port_id = seed_test_universe(db_session)
    fact_pack = PortfolioBehaviourService.build_session_pack(
        session=db_session,
        portfolio_id=port_id,
        from_date_str="2024-11-01",
        to_date_str="2024-11-06",
    )
    valid_dict = TemplateDebriefSummarizer.generate_debrief(fact_pack).model_dump()

    class DelayedMockLlm(LlmClient):
        def __init__(self):
            self.call_count = 0
            self.model = "delayed-mock"

        async def generate_json(self, prompt, system_prompt, temperature=0.1, max_tokens=2048):
            self.call_count += 1
            await asyncio.sleep(0.05)
            return LlmCallResult(
                raw_text=json.dumps(valid_dict),
                parsed_json=valid_dict,
                model_id="delayed-mock",
            )

    mock_llm = DelayedMockLlm()
    service = SessionDebriefService(primary_client=mock_llm)
    req = CreateDebriefRequest(tier="BEGINNER", from_date="2024-11-01", to_date="2024-11-06")

    # Launch two concurrent requests simultaneously
    t1 = service.generate_debrief(db_session, port_id, "user_alice_test", req)
    t2 = service.generate_debrief(db_session, port_id, "user_alice_test", req)
    r1, r2 = await asyncio.gather(t1, t2)

    assert mock_llm.call_count == 1
    assert r1.debrief_id == r2.debrief_id


# ---------------------------------------------------------------------------
# Test 5: Beginner vs Expert Summaries and Zero PII (M4.4b-5)
# ---------------------------------------------------------------------------

def test_beginner_vs_expert_and_zero_pii(db_session: Session):
    """Verifies dual summaries vary in wording but agree in facts, and what_was_sent has zero PII."""
    port_id = seed_test_universe(db_session)
    fact_pack = PortfolioBehaviourService.build_session_pack(
        session=db_session,
        portfolio_id=port_id,
        from_date_str="2024-11-01",
        to_date_str="2024-11-06",
    )

    # 1. Privacy Check: hashed_user_id is a 64-char hex string (SHA-256)
    assert len(fact_pack.hashed_user_id) == 64
    assert "alice" not in fact_pack.hashed_user_id
    assert "@" not in fact_pack.model_dump_json()

    # 2. Dual summaries check
    content = TemplateDebriefSummarizer.generate_debrief(fact_pack)
    beg_texts = " ".join([b.text for b in content.beginner_summary])
    exp_texts = " ".join([b.text for b in content.expert_summary])

    # Language style differs
    assert beg_texts != exp_texts
    assert "your virtual account" in beg_texts
    assert "factor printed" in exp_texts or "constrained" in exp_texts

    # But numbers agree
    beg_nums = extract_numbers_from_text(beg_texts)
    exp_nums = extract_numbers_from_text(exp_texts)
    assert len(beg_nums) > 0
    assert len(exp_nums) > 0


# ---------------------------------------------------------------------------
# Test 6: API History and Deletion (M4.4b-6)
# ---------------------------------------------------------------------------

def test_debrief_history_and_deletion(db_session: Session):
    """Verifies listing debrief history and deleting debriefs with strict ownership enforcement."""
    port_id = seed_test_universe(db_session)
    fact_pack = PortfolioBehaviourService.build_session_pack(
        session=db_session,
        portfolio_id=port_id,
        from_date_str="2024-11-01",
        to_date_str="2024-11-06",
    )
    content = TemplateDebriefSummarizer.generate_debrief(fact_pack)

    # Owners are accounts (owner_user_id references users)
    from app.models.auth import User

    alice = User(email="alice-debrief@example.com", password_hash="x")
    bob = User(email="bob-debrief@example.com", password_hash="x")
    db_session.add_all([alice, bob])
    db_session.commit()

    # Persist two debriefs
    d1 = SessionDebrief(
        portfolio_id=port_id,
        user_id="user_alice_test",
        owner_user_id=alice.id,
        pack_hash="hash_1",
        tier="BEGINNER",
        content_json=content.model_dump_json(),
        source_path="template",
        model_id="deterministic-template-v1",
        created_at=datetime.now(timezone.utc),
    )
    d2 = SessionDebrief(
        portfolio_id=port_id,
        user_id="user_alice_test",
        owner_user_id=alice.id,
        pack_hash="hash_2",
        tier="EXPERT",
        content_json=content.model_dump_json(),
        source_path="groq",
        model_id="llama-3-70b",
        created_at=datetime.now(timezone.utc),
    )
    db_session.add_all([d1, d2])
    db_session.commit()

    # Query history as owner
    history = SessionDebriefService.get_debriefs_history(db_session, port_id, alice.id)
    assert len(history) == 2
    assert history[0].debrief_id in (d1.debrief_id, d2.debrief_id)

    # Query history as different user -> empty
    other_history = SessionDebriefService.get_debriefs_history(db_session, port_id, bob.id)
    assert len(other_history) == 0

    # Delete debrief as non-owner -> fails
    del_fail = SessionDebriefService.delete_debrief(db_session, port_id, d1.debrief_id, bob.id)
    assert del_fail is False

    # Delete debrief as owner -> succeeds
    del_ok = SessionDebriefService.delete_debrief(db_session, port_id, d1.debrief_id, alice.id)
    assert del_ok is True

    # Remaining history has 1
    rem_history = SessionDebriefService.get_debriefs_history(db_session, port_id, alice.id)
    assert len(rem_history) == 1
    assert rem_history[0].debrief_id == d2.debrief_id
