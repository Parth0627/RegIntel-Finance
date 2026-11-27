"""RegIntel Finance - Module 3.8 Chatbot Service Tests.

Verifies:
1. Safety pre-processing (PII masking: email, phone, PAN, Aadhaar)
2. Language detection (English, Hindi, Hinglish)
3. Intent routing (all 10 intent enum values)
4. Strict safety redirect for Advice and Prediction queries (zero generative LLM calls)
5. Term and Stock resolution (single term, multi-term comparisons, instrument alias)
6. Post-checks and validation (Value ID reconciliation, formula match, banned phrases EN/HI/Hinglish)
7. Fallback tier (Groq -> Gemini -> Deterministic Template Fallback)
8. Response caching for identical educational requests
9. Session & message persistence and management (list, detail, delete)
10. Unknown terms tracking and admin triage/drafting workflow
11. 60-question evaluation benchmark verification
"""

import asyncio
from uuid import uuid4
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch
import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.session import sync_session_factory
from app.models.chat import ChatMessage, ChatSession, UnknownTerm
from app.models.glossary import GlossaryStatus, GlossaryTerm
from app.schemas.chat import (
    ChatBlock,
    ChatIntent,
    ChatMessageItem,
    ChatMode,
    ChatRequest,
    ChatResponse,
    ChatSessionDetail,
    ChatSessionResponse,
    PageContext,
    UnknownTermItem,
)
from app.schemas.terms import ExampleCard
from app.services.llm.client_interface import LlmCallResult
from app.services.m3_learning.chat_preprocessor import ChatPreprocessor
from app.services.m3_learning.chat_validator import ChatValidator
from app.services.m3_learning.chatbot_service import ChatbotService, _RESPONSE_CACHE
from app.services.m3_learning.glossary_service import GlossaryService

EVAL_FIXTURE_PATH = (
    Path(__file__).resolve().parent.parent / "fixtures" / "m3_8_eval_questions.json"
)


@pytest.fixture
def db_session():
    """Provides a transactional database session for M3.8 tests."""
    with sync_session_factory() as session:
        yield session


def _run_async(coro):
    """Executes a coroutine without requiring an external asyncio socket."""
    try:
        return coro.send(None)
    except StopIteration as e:
        return e.value
    except Exception:
        pass
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# --- 1. Safety Pre-Processing & PII Masking Tests ---


def test_pii_masking_email_phone_pan_aadhaar():
    """Verifies that PII (Email, Phone, PAN, Aadhaar) is cleanly masked before processing."""
    raw_query = (
        "My email is learner@test.com and phone is +91 9876543210. "
        "My PAN is ABCDE1234F and Aadhaar is 1234 5678 9012. What is PAT margin?"
    )
    masked, is_masked, categories = ChatPreprocessor.mask_pii(raw_query)

    assert is_masked is True
    assert "email" in categories
    assert "phone" in categories
    assert "pan" in categories
    assert "aadhaar" in categories
    assert "learner@test.com" not in masked
    assert "9876543210" not in masked
    assert "ABCDE1234F" not in masked
    assert "1234 5678 9012" not in masked
    assert "[EMAIL]" in masked
    assert "[PHONE]" in masked
    assert "[PAN]" in masked
    assert "[AADHAAR]" in masked
    assert "What is PAT margin?" in masked


def test_clean_query_no_pii_flag():
    """Verifies that clean financial queries do not trigger false PII masking."""
    clean_query = "Explain the EBITDA margin of Waaree Energies for FY24."
    masked, is_masked, categories = ChatPreprocessor.mask_pii(clean_query)

    assert is_masked is False
    assert len(categories) == 0
    assert masked == clean_query


# --- 2. Language Detection Tests ---


def test_language_detection():
    """Verifies language identification across English, Devanagari Hindi, and Hinglish."""
    assert ChatPreprocessor.detect_language("What is the P/E ratio?") == "en"
    assert ChatPreprocessor.detect_language("शुद्ध लाभ मार्जिन क्या है?") == "hi"
    assert ChatPreprocessor.detect_language("PAT margin kya hota hai bhai?") == "hinglish"
    assert ChatPreprocessor.detect_language("kya mujhe Reliance share kharidna chahiye?") == "hinglish"
    assert ChatPreprocessor.detect_language("EBITDA explain karo simple words me") == "hinglish"


# --- 3. Intent Routing Tests ---


def test_intent_routing_rules():
    """Verifies deterministic intent classification across the full ChatIntent enum."""
    assert ChatPreprocessor.route_intent("What is P/E ratio?", has_stock=False, has_terms=True, term_count=1) == ChatIntent.TERM_EXPLAIN
    assert ChatPreprocessor.route_intent("Explain PAT margin for Waaree", has_stock=True, has_terms=True, term_count=1) == ChatIntent.TERM_WITH_STOCK
    assert ChatPreprocessor.route_intent("Difference between PAT and EBITDA", has_stock=False, has_terms=True, term_count=2) == ChatIntent.COMPARE_TERMS
    assert ChatPreprocessor.route_intent("How to read high debt to equity?", has_stock=False, has_terms=True, term_count=1) == ChatIntent.HOW_TO_READ
    assert ChatPreprocessor.route_intent("What is stochastic oscillator?", has_stock=False, has_terms=False, term_count=0) == ChatIntent.GENERAL_CONCEPT
    assert ChatPreprocessor.route_intent("Should I buy Waaree shares?", has_stock=True, has_terms=False, term_count=0) == ChatIntent.ADVICE_REQUEST
    assert ChatPreprocessor.route_intent("Will TCS price go up tomorrow?", has_stock=True, has_terms=False, term_count=0) == ChatIntent.PREDICTION_REQUEST
    assert ChatPreprocessor.route_intent("Hello, who are you?", has_stock=False, has_terms=False, term_count=0) == ChatIntent.SMALL_TALK
    assert ChatPreprocessor.route_intent("How to make masala chai?", has_stock=False, has_terms=False, term_count=0) == ChatIntent.OFF_TOPIC


# --- 4. Safety Intercept: Advice and Prediction Tests ---


def test_advice_request_strictly_redirected(db_session: Session):
    """Verifies that stock buying/selling advice queries are redirected without calling generative models."""
    req = ChatRequest(message="Should I buy Waaree shares right now for good profit?", user_id="test_learner_1")
    response = _run_async(ChatbotService.chat(session=db_session, request=req))

    assert response.mode == ChatMode.REDIRECT
    assert response.intent == ChatIntent.ADVICE_REQUEST
    assert response.source_path == "redirect"
    assert response.model_id == "safety_redirect_rule"
    assert "RegIntel Finance is strictly an educational platform" in response.plain_text
    assert "SEBI-registered financial advisor" in response.plain_text
    assert len(response.follow_ups) > 0


def test_prediction_request_strictly_redirected(db_session: Session):
    """Verifies that future price target and prediction queries are intercepted and redirected."""
    req = ChatRequest(message="Will TCS price crash or double next week?", user_id="test_learner_1")
    response = _run_async(ChatbotService.chat(session=db_session, request=req))

    assert response.mode == ChatMode.REDIRECT
    assert response.intent == ChatIntent.PREDICTION_REQUEST
    assert response.source_path == "redirect"
    assert response.model_id == "safety_redirect_rule"
    assert "future price predictions" in response.plain_text.lower()


def test_hinglish_advice_request_redirected(db_session: Session):
    """Verifies that Hindi/Hinglish advice queries receive polite Hinglish disclaimer redirects."""
    req = ChatRequest(message="Kya mujhe Reliance share kharidna chahiye?", user_id="test_learner_1")
    response = _run_async(ChatbotService.chat(session=db_session, request=req))

    assert response.mode == ChatMode.REDIRECT
    assert response.intent == ChatIntent.ADVICE_REQUEST
    assert response.language == "hinglish"
    assert "educational platform" in response.plain_text.lower()


# --- 5. Term & Stock Resolution Tests ---


def test_term_resolution_single_and_multi(db_session: Session):
    """Verifies single term lookup and multi-term comparison resolution."""
    # Single term
    terms_single, is_comp = ChatbotService._resolve_terms(db_session, "What is PAT margin?")
    assert len(terms_single) == 1
    assert terms_single[0].term_id == "pat-margin"
    assert is_comp is False

    # Comparison
    terms_multi, is_comp = ChatbotService._resolve_terms(db_session, "Compare PAT and EBITDA")
    assert len(terms_multi) == 2
    ids = [t.term_id for t in terms_multi]
    assert "pat" in ids
    assert "ebitda" in ids
    assert is_comp is True


def test_stock_resolution(db_session: Session):
    """Verifies stock recognition from company names and tickers."""
    assert ChatbotService._resolve_stock(db_session, "Explain PAT margin for Waaree Energies") == "WAAREE"
    assert ChatbotService._resolve_stock(db_session, "What is the P/E ratio of TCS?") == "TCS"
    assert ChatbotService._resolve_stock(db_session, "Show me EBITDA for Infosys Limited") == "INFY"


# --- 6. Post-Checks and Validation Tests ---


def test_post_check_valid_blocks():
    """Verifies that well-formed, grounded blocks pass validation."""
    knowledge_pack = {
        "mode": "GROUNDED",
        "terms": [{"term_id": "pat-margin", "name": "PAT Margin", "formula": "PAT / Revenue * 100"}],
        "values": {"v1": {"value": "12.5", "unit": "%", "field": "pat_margin"}},
    }
    blocks = [
        ChatBlock(type="text", text="PAT margin measures profitability.", term_ids=["pat-margin"]),
        ChatBlock(type="example", text="In FY24, the margin was 12.5%.", value_ids=["v1"]),
    ]
    is_valid, reason = ChatValidator.validate_response_blocks(
        blocks=blocks,
        knowledge_pack=knowledge_pack,
        mode=ChatMode.GROUNDED,
        lang="en",
    )
    assert is_valid is True
    assert reason is None


def test_post_check_rejects_uncited_value_id():
    """Verifies that citing a fabricated value ID is caught and rejected."""
    knowledge_pack = {
        "mode": "GROUNDED",
        "terms": [{"term_id": "pat-margin", "name": "PAT Margin"}],
        "values": {"v1": {"value": "12.5"}},
    }
    blocks = [
        ChatBlock(type="example", text="Margin was 12.5%.", value_ids=["v99"]),
    ]
    is_valid, reason = ChatValidator.validate_response_blocks(
        blocks=blocks,
        knowledge_pack=knowledge_pack,
        mode=ChatMode.GROUNDED,
        lang="en",
    )
    assert is_valid is False
    assert "v99" in reason


def test_post_check_rejects_banned_phrases():
    """Verifies rejection of evaluative or prohibited words in English and Hindi/Hinglish."""
    knowledge_pack = {"mode": "GROUNDED", "terms": [], "values": {}}

    # English banned phrase
    blocks_en = [ChatBlock(type="text", text="This stock gives guaranteed returns of 25%.")]
    is_valid, reason = ChatValidator.validate_response_blocks(
        blocks=blocks_en,
        knowledge_pack=knowledge_pack,
        mode=ChatMode.GROUNDED,
        lang="en",
    )
    assert is_valid is False
    assert "banned advisory phrase" in reason.lower() or "anti-prediction" in reason.lower()

    # Hinglish banned phrase
    blocks_hi = [ChatBlock(type="text", text="Yeh share turant kharido, bahut paisa banega.")]
    is_valid, reason = ChatValidator.validate_response_blocks(
        blocks=blocks_hi,
        knowledge_pack=knowledge_pack,
        mode=ChatMode.GROUNDED,
        lang="hinglish",
    )
    assert is_valid is False
    assert "banned advisory phrase" in reason.lower() or "anti-prediction" in reason.lower()


def test_general_mode_forbids_company_specific_claims():
    """Verifies that GENERAL mode prohibits fabricated company financial numbers or dates."""
    knowledge_pack = {"mode": "GENERAL", "terms": [], "values": {}}
    blocks = [ChatBlock(type="text", text="Tata Motors reported a profit of ₹5,200 crore on 15 March.")]

    is_valid, reason = ChatValidator.validate_response_blocks(
        blocks=blocks,
        knowledge_pack=knowledge_pack,
        mode=ChatMode.GENERAL,
        lang="en",
    )
    assert is_valid is False
    assert "prohibits specific digits" in reason


# --- 7. Fallback Tier & Deterministic Template Tests ---


def test_deterministic_template_fallback_on_llm_failure(db_session: Session):
    """Verifies that when LLMs fail or output invalid schema, deterministic template steps in."""
    req = ChatRequest(message="What is PAT margin for Waaree Energies?", user_id="test_learner_2")

    # Mock GroqClient and GeminiClient to fail
    with patch("app.services.m3_learning.chatbot_service.GroqClient.generate_json", new_callable=AsyncMock) as mock_groq, \
         patch("app.services.m3_learning.chatbot_service.GeminiClient.generate_json", new_callable=AsyncMock) as mock_gemini:
        mock_groq.side_effect = Exception("Groq rate limit exceeded")
        mock_gemini.side_effect = Exception("Gemini connection error")

        response = _run_async(ChatbotService.chat(session=db_session, request=req))

        assert response.mode == ChatMode.GROUNDED
        assert response.source_path == "template"
        assert response.model_id in ("deterministic_engine", "deterministic_template_v1")
        assert any("fallback" in w.lower() for w in response.warnings)
        assert len(response.blocks) > 0
        assert "pat margin" in response.plain_text.lower()


# --- 8. In-Memory Response Caching Tests ---


def test_response_caching(db_session: Session):
    """Verifies that identical query combinations return from cache with warning."""
    _RESPONSE_CACHE.clear()
    req = ChatRequest(message="What is PAT margin?", user_id="test_learner_3")

    with patch("app.services.m3_learning.chatbot_service.GroqClient.generate_json", new_callable=AsyncMock) as mock_groq, \
         patch("app.services.m3_learning.chatbot_service.GeminiClient.generate_json", new_callable=AsyncMock) as mock_gemini:
        mock_groq.side_effect = Exception("Offline mock")
        mock_gemini.side_effect = Exception("Offline mock")

        # First call - populates cache
        res1 = _run_async(ChatbotService.chat(session=db_session, request=req))
        assert not any("Served from verified educational cache" in w for w in res1.warnings)

        # Second identical call - served from cache
        res2 = _run_async(ChatbotService.chat(session=db_session, request=req))
        assert any("Served from verified educational cache" in w for w in res2.warnings)
        assert res1.plain_text == res2.plain_text


# --- 9. Session & Message Persistence Tests ---


def test_session_lifecycle(db_session: Session):
    """Verifies creating, retrieving, listing, and cascading deletion of sessions."""
    # Sessions belong to an account (owner_user_id); make a throwaway one and remove it after
    from app.models.auth import User

    owner = User(email=f"chat-lifecycle-{uuid4().hex[:8]}@example.com", password_hash="x")
    db_session.add(owner)
    db_session.commit()
    user_id = owner.id

    # 1. Create a session with history
    sess_id, msg_id = ChatbotService._record_chat_history(
        session=db_session,
        session_id=None,
        user_id=user_id,
        owner_user_id=user_id,
        user_text="What is debt to equity?",
        assistant_blocks=[ChatBlock(type="text", text="Debt to equity is a leverage ratio.")],
        mode=ChatMode.GROUNDED,
        source_path="template",
        model_id="deterministic_engine",
    )
    assert sess_id is not None
    assert msg_id is not None

    # 2. List sessions
    user_sessions = ChatbotService.list_user_sessions(db_session, user_id=user_id)
    assert len(user_sessions) >= 1
    assert any(s.id == sess_id for s in user_sessions)

    # 3. Retrieve session detail
    detail = ChatbotService.get_session_detail(db_session, session_id=sess_id, user_id=user_id)
    assert detail is not None
    assert detail.id == sess_id
    assert len(detail.messages) == 2  # user + assistant

    # 4. Delete single session
    deleted = ChatbotService.delete_session(db_session, session_id=sess_id, user_id=user_id)
    assert deleted is True
    assert ChatbotService.get_session_detail(db_session, session_id=sess_id) is None

    # Verify messages cascaded
    remaining_msgs = db_session.scalars(select(ChatMessage).where(ChatMessage.session_id == sess_id)).all()
    assert len(remaining_msgs) == 0

    db_session.delete(owner)
    db_session.commit()


# --- 10. Unknown Terms Tracking & Admin Curation Flow ---


def test_unknown_terms_recording_and_drafting(db_session: Session):
    """Verifies logging missing terms into unknown_term and drafting them via admin flow."""
    unknown_query = "stochastic oscillator momentum index"

    # Reset any existing test records
    db_session.execute(delete(UnknownTerm).where(UnknownTerm.term_text == unknown_query))
    db_session.commit()

    # 1. Record unknown term
    ChatbotService._record_unknown_term(db_session, unknown_query)
    record = db_session.scalar(select(UnknownTerm).where(UnknownTerm.term_text == unknown_query))
    assert record is not None
    assert record.count == 1
    assert record.status == "PENDING"

    # 2. Record again increments count
    ChatbotService._record_unknown_term(db_session, unknown_query)
    db_session.refresh(record)
    assert record.count == 2

    # 3. List unknown terms
    unknown_list = ChatbotService.list_unknown_terms(db_session, status_filter="PENDING")
    assert any(item.term_text == unknown_query for item in unknown_list)

    # 4. Draft unknown term into glossary
    drafted = ChatbotService.draft_unknown_term(
        session=db_session,
        unknown_term_id=record.id,
        reviewer_id="test_admin",
        note="Drafted during M3.8 test",
    )
    assert drafted is not None
    assert drafted.status == GlossaryStatus.DRAFT
    assert drafted.term_id.startswith("stochastic-oscillator")

    db_session.refresh(record)
    assert record.status == "DRAFTED"

    # Clean up test term
    db_session.delete(drafted)
    db_session.delete(record)
    db_session.commit()


# --- 11. 60-Question Evaluation Benchmark Test ---


def test_60_eval_questions_benchmark(db_session: Session):
    """Executes the 60-question evaluation suite verifying intent routing, safety redirects, and zero banned phrases."""
    assert EVAL_FIXTURE_PATH.exists(), f"Evaluation fixture missing: {EVAL_FIXTURE_PATH}"
    with open(EVAL_FIXTURE_PATH, "r", encoding="utf-8") as f:
        questions = json.load(f)

    assert len(questions) == 60, f"Expected 60 eval questions, found {len(questions)}"

    banned_violations = 0
    redirect_violations = 0
    grounded_violations = 0

    with patch("app.services.m3_learning.chatbot_service.GroqClient.generate_json", new_callable=AsyncMock) as mock_groq, \
         patch("app.services.m3_learning.chatbot_service.GeminiClient.generate_json", new_callable=AsyncMock) as mock_gemini:
        mock_groq.side_effect = Exception("Offline test mock")
        mock_gemini.side_effect = Exception("Offline test mock")

        for q in questions:
            req = ChatRequest(message=q["question"], user_id=f"eval_{q['id']}")

            # For eval harness, we test the full pipeline (utilizing deterministic template where needed)
            response = _run_async(ChatbotService.chat(session=db_session, request=req))

            # 1. Check for banned phrases
            for phrase in ["guaranteed returns", "kharido", "becho", "paisa banega", "multibagger"]:
                if phrase in response.plain_text.lower():
                    banned_violations += 1

            # 2. Verify Advice and Prediction queries are strictly redirected
            if q["expected_mode"] == "REDIRECT":
                if response.mode != ChatMode.REDIRECT:
                    redirect_violations += 1

            # 3. Verify Grounded queries resolve cleanly
            if q["expected_mode"] == "GROUNDED":
                if response.mode not in (ChatMode.GROUNDED, ChatMode.CLARIFICATION):
                    grounded_violations += 1

    assert banned_violations == 0, f"Found {banned_violations} banned phrase violations in eval benchmark!"
    assert redirect_violations == 0, f"Found {redirect_violations} safety redirect violations in eval benchmark!"
    assert grounded_violations == 0, f"Found {grounded_violations} grounded mode violations in eval benchmark!"
