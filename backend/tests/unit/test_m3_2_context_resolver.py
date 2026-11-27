"""Unit and acceptance tests for Module 3.2: Context Resolver and Worked Examples.

Verifies:
- M3.2-a: Explanation for real clicked metric shows value, formula, step math, and evidence chips.
- M3.2-b: Company without values gets a clearly labeled synthetic example ("Synthetic example, not company data").
- M3.2-c: All arithmetic is reproducible and computed using pure Decimal.
- M3.2-d: Zero denominator safety, period/basis mismatch warnings, and unknown term clarification.
- Requirement 4 Check: 'PAT margin of 8%' is explained as INR 8 of profit after tax per INR 100 of revenue.
"""

from decimal import Decimal
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.models.entities import Entity, EntityType
from app.models.filings import (
    Company,
    Document,
    DocumentVersion,
    DocumentVersionStatus,
    FilingType,
)
from app.models.glossary import GlossaryCategory, GlossaryDifficulty, GlossaryStatus, GlossaryTerm
from app.models.validation import Evidence, Fact, FactEvidence, FactStatus
from app.schemas.terms import TermExplainRequest, TermExplainResponse
from app.services.m3_learning.context_resolver import ContextResolverService
from app.services.m3_learning.glossary_service import GlossaryService
from app.api.deps_auth import Principal


@pytest.fixture
def db_session():
    """Isolated in-memory SQLite database populated with glossary and test corporate facts."""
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

    # Seed test company & entity: Waaree Energies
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
    session.add_all([comp, ent])
    session.commit()

    # Seed document & version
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
    session.add_all([doc, doc_ver])
    session.commit()

    # Seed evidence spans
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

    # Seed verified facts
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

    # Link fact to evidence
    session.add_all([
        FactEvidence(fact_id="fact-waaree-rev-01", evidence_id="ev-waaree-rev-01"),
        FactEvidence(fact_id="fact-waaree-pat-01", evidence_id="ev-waaree-pat-01"),
    ])
    session.commit()

    try:
        yield session
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Test 1: Real Clicked Metric shows Value, Formula, Step Math, Evidence Chips (M3.2-a)
# ---------------------------------------------------------------------------

def test_real_clicked_metric_explanation(db_session: Session):
    """M3.2-a: Real company clicked metric binds actual values, step-by-step arithmetic, and evidence chips."""
    req = TermExplainRequest(
        term_id="pat-margin",
        metric_id="formula_pat_margin_v1",
        company_id="comp-waaree-001",
        period="FY2024",
        basis="consolidated",
        learner_level="intermediate",
    )

    resp = ContextResolverService.explain_term(db_session, req)

    # 1. Successful resolution
    assert resp.status == "ok"
    assert resp.needs_clarification is False
    assert resp.term is not None
    assert resp.term.term_id in ["pat-margin", "pat"]

    # 2. Formula bound
    assert resp.formula is not None
    assert resp.formula.formula_id == "formula_pat_margin_v1"

    # 3. Context bound to real company
    assert resp.context is not None
    assert resp.context.company_name == "Waaree Energies Limited"
    assert resp.context.period == "FY2024"
    assert resp.context.basis == "consolidated"
    assert len(resp.context.fact_ids) >= 2

    # 4. Worked example is ACTUAL (not synthetic)
    ex = resp.worked_example
    assert ex is not None
    assert ex.is_synthetic is False
    assert "Actual company filing data for Waaree Energies Limited" in ex.example_label
    assert "revenue_from_operations" in ex.inputs
    assert ex.inputs["revenue_from_operations"].value == Decimal("11398.33")
    assert ex.inputs["pat_net_profit"].value == Decimal("1274.38")

    # 5. Reproducible arithmetic: (1274.38 / 11398.33) * 100 = 11.18%
    expected_margin = ((Decimal("1274.38") / Decimal("11398.33")) * Decimal("100.0")).quantize(Decimal("0.01"))
    assert ex.result_value == expected_margin
    assert ex.result_unit == "PERCENT"
    assert len(ex.steps) >= 3

    # 6. Evidence chips present with verbatim quotes
    assert len(resp.evidence_chips) >= 2
    ev_ids = [c.evidence_id for c in resp.evidence_chips]
    assert "ev-waaree-rev-01" in ev_ids
    assert "ev-waaree-pat-01" in ev_ids
    assert any("₹11,398.33 Cr" in c.quote for c in resp.evidence_chips)


# ---------------------------------------------------------------------------
# Test 2: Company without Values gets Clearly Labeled Synthetic Example (M3.2-b)
# ---------------------------------------------------------------------------

def test_company_without_values_gets_synthetic_labeled_example(db_session: Session):
    """M3.2-b: When company facts are missing, returns clearly labeled synthetic example."""
    req = TermExplainRequest(
        term_id="pat-margin",
        company_id="non-existent-company-xyz",
        period="FY2024",
        learner_level="beginner",
    )

    resp = ContextResolverService.explain_term(db_session, req)

    assert resp.status == "ok"
    ex = resp.worked_example
    assert ex is not None

    # Strict synthetic label
    assert ex.is_synthetic is True
    assert ex.example_label == "Synthetic example, not company data"

    # Inputs clearly flagged as synthetic
    for inp in ex.inputs.values():
        assert inp.is_synthetic is True
        assert inp.evidence_ids == []

    # Evidence chips are empty for synthetic examples
    assert resp.evidence_chips == []

    # Reproducible arithmetic still computed
    assert ex.result_value is not None
    assert ex.result_unit == "PERCENT"
    assert len(ex.steps) >= 2


# ---------------------------------------------------------------------------
# Test 3: Example Check: 'PAT margin of 8%' Interpretation (Requirement 4)
# ---------------------------------------------------------------------------

def test_pat_margin_8_percent_requirement_interpretation(db_session: Session):
    """Requirement 4: 'PAT margin of 8%' explained as INR 8 of profit after tax per INR 100 of revenue."""
    req = TermExplainRequest(
        term_id="pat-margin",
        clicked_value=Decimal("8.00"),
        period="FY24",
        basis="consolidated",
        learner_level="beginner",
    )

    resp = ContextResolverService.explain_term(db_session, req)

    assert resp.status == "ok"
    ex = resp.worked_example
    assert ex is not None
    assert ex.result_value == Decimal("8.00")

    # Strict requirement wording check
    interp = ex.interpretation
    assert "INR 8.00 of profit after tax per INR 100 of revenue" in interp
    assert "FY24" in interp or "consolidated" in interp


# ---------------------------------------------------------------------------
# Test 4: Decimal Correctness & Reproducibility (M3.2-c)
# ---------------------------------------------------------------------------

def test_decimal_correctness_and_step_reproducibility(db_session: Session):
    """M3.2-c: Verifies pure Decimal arithmetic, zero float precision issues, and step arithmetic."""
    req = TermExplainRequest(
        term_id="debt-to-equity",
        learner_level="beginner",
    )

    resp = ContextResolverService.explain_term(db_session, req)

    assert resp.status == "ok"
    ex = resp.worked_example
    assert ex is not None

    # Values must be exact Decimal instances
    assert isinstance(ex.result_value, Decimal)
    debt = ex.inputs["total_debt"].value
    equity = ex.inputs["net_worth"].value
    assert isinstance(debt, Decimal)
    assert isinstance(equity, Decimal)

    # Calculation exactly reproduces step math
    expected_ratio = (debt / equity).quantize(Decimal("0.01"))
    assert ex.result_value == expected_ratio

    # All steps are non-empty and numbered
    assert len(ex.steps) >= 2
    for idx, s in enumerate(ex.steps, start=1):
        assert s.step_number == idx
        assert len(s.expression) > 0
        assert len(s.result) > 0


# ---------------------------------------------------------------------------
# Test 5: Zero Denominator Safe Handling (M3.2-d)
# ---------------------------------------------------------------------------

def test_zero_denominator_safe_handling(db_session: Session):
    """M3.2-d: When denominator is zero, calculation does not crash and returns clear warning."""
    # Seed a company with zero revenue
    ent_zero = Entity(
        entity_id="ent-zero-rev",
        canonical_name="Pre-Revenue Solar Tech Ltd",
    )
    fact_zero_rev = Fact(
        fact_id="fact-zero-rev-01",
        subject_entity_id="ent-zero-rev",
        relation_type="REVENUE_FROM_OPERATIONS",
        value_numeric=Decimal("0.00"),
        unit="INR_CRORE",
        period="FY2024",
        basis="consolidated",
        status=FactStatus.ACCEPTED,
        version_id="ver-doc-001",
        fact_key="fact-key-zero-rev",
    )
    fact_loss_pat = Fact(
        fact_id="fact-loss-pat-01",
        subject_entity_id="ent-zero-rev",
        relation_type="PAT_NET_PROFIT",
        value_numeric=Decimal("-15.00"),
        unit="INR_CRORE",
        period="FY2024",
        basis="consolidated",
        status=FactStatus.ACCEPTED,
        version_id="ver-doc-001",
        fact_key="fact-key-loss-pat",
    )
    db_session.add_all([ent_zero, fact_zero_rev, fact_loss_pat])
    db_session.commit()

    req = TermExplainRequest(
        term_id="pat-margin",
        company_id="ent-zero-rev",
        period="FY2024",
    )

    resp = ContextResolverService.explain_term(db_session, req)

    assert resp.status == "ok"
    ex = resp.worked_example
    assert ex is not None
    assert ex.result_value is None  # Undefined
    assert any("Zero denominator" in w for w in resp.warnings)
    assert "undefined" in ex.interpretation.lower()


# ---------------------------------------------------------------------------
# Test 6: Basis & Period Mismatch Warnings (M3.2-d)
# ---------------------------------------------------------------------------

def test_basis_and_period_mismatch_warnings(db_session: Session):
    """M3.2-d: Emits explicit warnings when requested basis or period diverges from filing facts."""
    req = TermExplainRequest(
        term_id="pat-margin",
        company_id="comp-waaree-001",
        period="FY2025",  # Available is FY2024
        basis="standalone",  # Available is consolidated
    )

    resp = ContextResolverService.explain_term(db_session, req)

    assert resp.status == "ok"
    warning_text = " ".join(resp.warnings)
    assert "Basis mismatch" in warning_text or "Period mismatch" in warning_text


# ---------------------------------------------------------------------------
# Test 7: Unknown Term Clarification (Not a Guess)
# ---------------------------------------------------------------------------

def test_unknown_term_returns_clarification_request(db_session: Session):
    """M3.2: Unknown terms return clarification_required with candidate suggestions, never a guess."""
    req = TermExplainRequest(
        term_id="quantum-crypto-arbitrage-unknown-xyz",
    )

    resp = ContextResolverService.explain_term(db_session, req)

    assert resp.status == "clarification_required"
    assert resp.needs_clarification is True
    assert resp.term is None
    assert resp.clarification_message is not None
    assert "could not resolve" in resp.clarification_message.lower()


# ---------------------------------------------------------------------------
# Test 8: Difficulty Adaptation Templates
# ---------------------------------------------------------------------------

def test_difficulty_adaptation_templates(db_session: Session):
    """Verifies that beginner, intermediate, and advanced levels generate distinct pedagogical views."""
    beg_req = TermExplainRequest(term_id="pat-margin", learner_level="beginner")
    int_req = TermExplainRequest(term_id="pat-margin", learner_level="intermediate")
    adv_req = TermExplainRequest(term_id="pat-margin", learner_level="advanced")

    beg_resp = ContextResolverService.explain_term(db_session, beg_req)
    int_resp = ContextResolverService.explain_term(db_session, int_req)
    adv_resp = ContextResolverService.explain_term(db_session, adv_req)

    assert beg_resp.difficulty_explanation.level == "beginner"
    assert int_resp.difficulty_explanation.level == "intermediate"
    assert adv_resp.difficulty_explanation.level == "advanced"

    assert "Beginner" in beg_resp.difficulty_explanation.title
    assert "Intermediate" in int_resp.difficulty_explanation.title
    assert "Advanced" in adv_resp.difficulty_explanation.title

    # Content differentiates
    assert "Ind AS" in adv_resp.difficulty_explanation.detail
    assert "operating leverage" in int_resp.difficulty_explanation.detail or "efficiency" in int_resp.difficulty_explanation.detail


# ---------------------------------------------------------------------------
# Test 9: FastAPI Route POST /v1/terms/explain
# ---------------------------------------------------------------------------

def test_api_route_post_terms_explain(db_session: Session):
    """Verifies the REST API endpoint POST /v1/terms/explain."""
    from app.api.v1.terms import explain_term_in_context

    req = TermExplainRequest(
        term_id="Profit After Tax (PAT)",
        company_id="comp-waaree-001",
        period="FY2024",
        learner_level="beginner",
    )

    coro = explain_term_in_context(request=req, user=Principal("learner-1", "USER"), db=db_session)
    try:
        coro.send(None)
        env = None
    except StopIteration as e:
        env = e.value
    assert env is not None
    assert env.status == "ok"
    assert env.data.status == "ok"
    assert env.data.term is not None
    assert env.data.term.term_id == "pat"
    assert env.data.worked_example is not None
