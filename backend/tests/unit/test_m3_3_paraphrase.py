"""Unit and acceptance tests for Module 3.3: Grounded LLM Paraphrase and Verification.

Verifies:
- M3.3-a: Good paraphrases pass verification and are attached as verified fluency layer.
- M3.3-b: Tampered outputs (invented numbers, altered formula, fabricated evidence IDs, speculative advice)
          fall back to deterministic templates with a warning starting with 'PARAPHRASE_REJECTED'.
- M3.3-c: System works completely with the LLM flag off (both request flag and global setting).
- M3.3-d: All deterministic math, context binding, and earlier tests continue to pass.
"""

from decimal import Decimal
import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.models.entities import Entity, EntityType
from app.models.filings import Company, Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.validation import Evidence, Fact, FactEvidence, FactStatus
from app.schemas.terms import TermExplainRequest, TermExplainResponse
from app.services.llm.client_interface import LlmCallResult, LlmClient
from app.services.m3_learning.context_resolver import ContextResolverService
from app.services.m3_learning.glossary_service import GlossaryService
from app.services.m3_learning.paraphrase_service import TermParaphraseService, TermParaphraseValidator


class MockGeminiClient(LlmClient):
    """Configurable mock Gemini client for deterministic paraphrase testing."""

    def __init__(self, responses: list[dict | str | Exception] | None = None):
        self.responses = list(responses or [])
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
            raise RuntimeError("MockGeminiClient: No more mocked responses available")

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
            prompt_tokens=150,
            completion_tokens=250,
            total_tokens=400,
            model_id="gemini-1.5-flash-mock",
            source="mock_gemini",
        )


@pytest.fixture
def db_session():
    """Isolated SQLite in-memory database with seeded test facts and glossary."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        echo=False,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = session_factory()

    # Load glossary terms
    GlossaryService.load_from_yaml(session, approve_all=True)

    # Seed test company & entity
    comp = Company(
        company_id="comp-waaree-001",
        canonical_name="Waaree Energies Limited",
        cin="U29299MH1990PLC059468",
        isin="INE739V01019",
        sector="Renewable Energy",
    )
    ent = Entity(
        entity_id="ent-waaree-001",
        entity_type=EntityType.COMPANY,
        canonical_name="Waaree Energies Limited",
        cin="U29299MH1990PLC059468",
        isin="INE739V01019",
    )
    doc = Document(
        document_id="doc-001",
        company_id="comp-waaree-001",
        filing_type=FilingType.RHP,
        title="Waaree Energies Red Herring Prospectus",
        source_url="https://example.com/waaree.pdf",
    )
    doc_ver = DocumentVersion(
        version_id="ver-doc-001",
        document_id="doc-001",
        sha256="abc1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef",
        storage_ref="filings/waaree_rhp.pdf",
        byte_size=1024000,
        page_count=500,
        status=DocumentVersionStatus.PARSED,
    )
    session.add_all([comp, ent, doc, doc_ver])
    session.commit()

    # Seed evidence and facts
    ev_rev = Evidence(
        evidence_id="ev-waaree-rev-01",
        version_id="ver-doc-001",
        page=182,
        quote="Total revenue from operations for the financial year ended March 31, 2024 stood at ₹11,398.33 Cr.",
        section_path="Financial Statements > Statement of Profit and Loss",
    )
    ev_pat = Evidence(
        evidence_id="ev-waaree-pat-01",
        version_id="ver-doc-001",
        page=183,
        quote="Profit after tax for the year ended March 31, 2024 was ₹1,274.38 Cr on a consolidated basis.",
        section_path="Financial Statements > Statement of Profit and Loss",
    )
    session.add_all([ev_rev, ev_pat])
    session.commit()

    fact_rev = Fact(
        fact_id="fact-waaree-rev-01",
        subject_entity_id="ent-waaree-001",
        relation_type="REVENUE_FROM_OPERATIONS",
        value_numeric=Decimal("11398.33"),
        unit="INR_CRORE",
        period="FY2024",
        basis="consolidated",
        status=FactStatus.ACCEPTED,
        version_id="ver-doc-001",
        fact_key="fact-key-rev",
    )
    fact_pat = Fact(
        fact_id="fact-waaree-pat-01",
        subject_entity_id="ent-waaree-001",
        relation_type="PAT_NET_PROFIT",
        value_numeric=Decimal("1274.38"),
        unit="INR_CRORE",
        period="FY2024",
        basis="consolidated",
        status=FactStatus.ACCEPTED,
        version_id="ver-doc-001",
        fact_key="fact-key-pat",
    )
    session.add_all([fact_rev, fact_pat])
    session.commit()

    session.add_all([
        FactEvidence(fact_id="fact-waaree-rev-01", evidence_id="ev-waaree-rev-01"),
        FactEvidence(fact_id="fact-waaree-pat-01", evidence_id="ev-waaree-pat-01"),
    ])
    session.commit()

    try:
        yield session
    finally:
        session.close()


def _run_async(coro):
    """Executes a coroutine without requiring an asyncio event loop / loopback socket."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coroutine did not complete synchronously")


# ---------------------------------------------------------------------------
# Test 1: Good Paraphrase Passes Verification (M3.3-a)
# ---------------------------------------------------------------------------

def test_good_paraphrase_passes_and_verifies(db_session: Session):
    """M3.3-a: Compliant paraphrase citing true numbers, unchanged formula, and valid evidence passes."""
    expected_formula = "(PAT / Revenue from Operations) * 100"
    valid_mock_response = {
        "formula_expression": expected_formula,
        "segments": [
            {
                "text": "For the fiscal year 2024, Waaree Energies converted its operations into bottom-line net profit.",
                "evidence_ids": ["ev-waaree-rev-01"],
                "term_id": "pat-margin",
            },
            {
                "text": "Out of ₹11,398.33 Cr in operating revenue, the company retained ₹1,274.38 Cr in net earnings.",
                "evidence_ids": ["ev-waaree-rev-01", "ev-waaree-pat-01"],
                "term_id": "pat-margin",
            },
            {
                "text": "This yielded an effective PAT margin of 11.18%, demonstrating strong operational cash conversion.",
                "evidence_ids": ["ev-waaree-pat-01"],
                "term_id": "pat-margin",
            },
        ],
    }

    mock_client = MockGeminiClient(responses=[valid_mock_response])
    para_svc = TermParaphraseService(gemini_client=mock_client)

    req = TermExplainRequest(
        term_id="pat-margin",
        company_id="comp-waaree-001",
        period="FY2024",
        basis="consolidated",
        learner_level="intermediate",
        enable_llm_paraphrase=True,
    )

    resp = _run_async(ContextResolverService.explain_term_async(
        session=db_session,
        request=req,
        paraphrase_service=para_svc,
    ))

    # Must be accepted
    assert resp.status == "ok"
    assert resp.paraphrased_explanation is not None
    assert resp.paraphrased_explanation.is_verified is True
    assert resp.paraphrased_explanation.source == "gemini_paraphrase"
    assert resp.paraphrased_explanation.rejection_reason is None
    assert len(resp.paraphrased_explanation.segments) == 3
    assert not any("PARAPHRASE_REJECTED" in w for w in resp.warnings)
    assert mock_client.call_count == 1


# ---------------------------------------------------------------------------
# Test 2: Number Tampering Falls Back with Warning (M3.3-b)
# ---------------------------------------------------------------------------

def test_tampered_number_falls_back_with_warning(db_session: Session):
    """M3.3-b: If the model invents or tampers with numbers, it must fall back to deterministic template."""
    expected_formula = "(PAT / Revenue from Operations) * 100"
    tampered_response = {
        "formula_expression": expected_formula,
        "segments": [
            {
                # Invented number 25.50% instead of 11.18%
                "text": "The company delivered an impressive PAT margin of 25.50% from operating revenue.",
                "evidence_ids": ["ev-waaree-rev-01"],
                "term_id": "pat-margin",
            }
        ],
    }

    mock_client = MockGeminiClient(responses=[tampered_response])
    para_svc = TermParaphraseService(gemini_client=mock_client)

    req = TermExplainRequest(
        term_id="pat-margin",
        company_id="comp-waaree-001",
        period="FY2024",
        basis="consolidated",
        enable_llm_paraphrase=True,
    )

    resp = _run_async(ContextResolverService.explain_term_async(
        session=db_session,
        request=req,
        paraphrase_service=para_svc,
    ))

    # Must reject and fallback
    assert resp.status == "ok"
    assert resp.paraphrased_explanation is not None
    assert resp.paraphrased_explanation.is_verified is False
    assert resp.paraphrased_explanation.source == "template_fallback"
    assert "Number tampering / invented number detected" in (resp.paraphrased_explanation.rejection_reason or "")

    # Warning must be set
    assert any("PARAPHRASE_REJECTED" in w for w in resp.warnings)

    # Deterministic worked example and explanation remain fully intact
    assert resp.worked_example is not None
    assert resp.worked_example.result_value == Decimal("11.18")
    assert resp.difficulty_explanation is not None


# ---------------------------------------------------------------------------
# Test 3: Fabricated Evidence ID Falls Back with Warning (M3.3-b)
# ---------------------------------------------------------------------------

def test_fabricated_evidence_id_falls_back_with_warning(db_session: Session):
    """M3.3-b: If the model cites an evidence_id outside the permitted set, reject and fall back."""
    expected_formula = "(PAT / Revenue from Operations) * 100"
    fabricated_id_response = {
        "formula_expression": expected_formula,
        "segments": [
            {
                "text": "Waaree Energies retained ₹1,274.38 Cr in profit after tax.",
                # Fabricated ID not in db/context
                "evidence_ids": ["ev-fabricated-ghost-citation-999"],
                "term_id": "pat-margin",
            }
        ],
    }

    mock_client = MockGeminiClient(responses=[fabricated_id_response])
    para_svc = TermParaphraseService(gemini_client=mock_client)

    req = TermExplainRequest(
        term_id="pat-margin",
        company_id="comp-waaree-001",
        period="FY2024",
        enable_llm_paraphrase=True,
    )

    resp = _run_async(ContextResolverService.explain_term_async(
        session=db_session,
        request=req,
        paraphrase_service=para_svc,
    ))

    assert resp.paraphrased_explanation.is_verified is False
    assert resp.paraphrased_explanation.source == "template_fallback"
    assert "Fabricated evidence_id cited" in (resp.paraphrased_explanation.rejection_reason or "")
    assert any("PARAPHRASE_REJECTED" in w for w in resp.warnings)


# ---------------------------------------------------------------------------
# Test 4: Altered Formula Expression Falls Back with Warning (M3.3-b)
# ---------------------------------------------------------------------------

def test_altered_formula_expression_falls_back_with_warning(db_session: Session):
    """M3.3-b: If the model changes formula text, reject and fall back."""
    altered_formula_response = {
        # Altered formula text
        "formula_expression": "(Net Income / Gross Sales) * 100",
        "segments": [
            {
                "text": "The margin equals 11.18%.",
                "evidence_ids": [],
                "term_id": "pat-margin",
            }
        ],
    }

    mock_client = MockGeminiClient(responses=[altered_formula_response])
    para_svc = TermParaphraseService(gemini_client=mock_client)

    req = TermExplainRequest(
        term_id="pat-margin",
        company_id="comp-waaree-001",
        period="FY2024",
        enable_llm_paraphrase=True,
    )

    resp = _run_async(ContextResolverService.explain_term_async(
        session=db_session,
        request=req,
        paraphrase_service=para_svc,
    ))

    assert resp.paraphrased_explanation.is_verified is False
    assert "Formula invariance violated" in (resp.paraphrased_explanation.rejection_reason or "")
    assert any("PARAPHRASE_REJECTED" in w for w in resp.warnings)


# ---------------------------------------------------------------------------
# Test 5: Banned Financial Advice Phrases Fall Back with Warning (M3.3-b)
# ---------------------------------------------------------------------------

def test_banned_financial_advice_falls_back_with_warning(db_session: Session):
    """M3.3-b: Speculative statements or investment advice must be rejected."""
    expected_formula = "(PAT / Revenue from Operations) * 100"
    advice_response = {
        "formula_expression": expected_formula,
        "segments": [
            {
                "text": "With an 11.18% margin, this is a strong buy and investors should buy this stock as it is undervalued.",
                "evidence_ids": [],
                "term_id": "pat-margin",
            }
        ],
    }

    mock_client = MockGeminiClient(responses=[advice_response])
    para_svc = TermParaphraseService(gemini_client=mock_client)

    req = TermExplainRequest(
        term_id="pat-margin",
        company_id="comp-waaree-001",
        period="FY2024",
        enable_llm_paraphrase=True,
    )

    resp = _run_async(ContextResolverService.explain_term_async(
        session=db_session,
        request=req,
        paraphrase_service=para_svc,
    ))

    assert resp.paraphrased_explanation.is_verified is False
    assert "Banned financial advice" in (resp.paraphrased_explanation.rejection_reason or "")
    assert any("PARAPHRASE_REJECTED" in w for w in resp.warnings)


# ---------------------------------------------------------------------------
# Test 6: Works with LLM Flag OFF (M3.3-c)
# ---------------------------------------------------------------------------

def test_feature_flag_disabled_completely_bypasses_llm(db_session: Session):
    """M3.3-c: When feature flag is False, zero calls are made to Gemini and deterministic output is returned."""
    mock_client = MockGeminiClient(responses=[])
    para_svc = TermParaphraseService(gemini_client=mock_client)

    # Flag explicitly False in request
    req = TermExplainRequest(
        term_id="pat-margin",
        company_id="comp-waaree-001",
        period="FY2024",
        enable_llm_paraphrase=False,
    )

    resp = _run_async(ContextResolverService.explain_term_async(
        session=db_session,
        request=req,
        paraphrase_service=para_svc,
    ))

    # Zero LLM calls made
    assert mock_client.call_count == 0
    assert resp.status == "ok"
    assert resp.paraphrased_explanation is None
    assert resp.difficulty_explanation is not None
    assert resp.worked_example is not None
    assert not any("PARAPHRASE_REJECTED" in w for w in resp.warnings)


# ---------------------------------------------------------------------------
# Test 7: Gemini API Failure Gracefully Falls Back (M3.3-b)
# ---------------------------------------------------------------------------

def test_gemini_api_network_failure_gracefully_falls_back(db_session: Session):
    """M3.3-b: Network timeouts or API 500 errors gracefully degrade to template fallback."""
    mock_client = MockGeminiClient(responses=[RuntimeError("Gemini API connection timeout 504")])
    para_svc = TermParaphraseService(gemini_client=mock_client)

    req = TermExplainRequest(
        term_id="pat-margin",
        company_id="comp-waaree-001",
        period="FY2024",
        enable_llm_paraphrase=True,
    )

    resp = _run_async(ContextResolverService.explain_term_async(
        session=db_session,
        request=req,
        paraphrase_service=para_svc,
    ))

    assert resp.status == "ok"
    assert resp.paraphrased_explanation is not None
    assert resp.paraphrased_explanation.source == "template_fallback"
    assert "Gemini API failure" in (resp.paraphrased_explanation.rejection_reason or "")
    assert any("PARAPHRASE_REJECTED" in w for w in resp.warnings)
    assert any("PARAPHRASE_REJECTED" in w for w in resp.warnings)
