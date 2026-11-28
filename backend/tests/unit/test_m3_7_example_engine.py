"""RegIntel Finance - Module 3.7 Knowledge Base & Example Engine Tests.

Verifies:
1. Schema extension & model columns (Alembic 0016).
2. Authoring script: produces DRAFT only, preserves APPROVED, audit trail.
3. Admin review flow (approve/reject endpoints and audit log).
4. Public endpoints serve APPROVED only (404 on DRAFT).
5. Known-Answer Tests across 8 diverse fixtures:
   - Verified (M1 Waaree PAT margin with evidence chips)
   - Provider-only (TCS PAT margin)
   - Mixed (Waaree P/E ratio: market price + filing EPS)
   - Synthetic (Hypothetical model default)
   - Missing input (Explicit 'not available' note, never zero)
   - Negative earnings (P/E ratio marked 'not meaningful', result_value=None)
   - Financial sector (Bank Debt-to-Equity marked 'not comparable')
   - Multi-period trend (3-5 periods with step comparison)
6. Neutral vocabulary validation (no evaluative words: good, bad, buy, sell, cheap, expensive, target price).
7. Pure Decimal arithmetic & Float grep test.
"""

from decimal import Decimal
import inspect
import re
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.db.session import sync_session_factory
from app.models.glossary import GlossaryCategory, GlossaryDifficulty, GlossaryStatus, GlossaryTerm
from app.schemas.terms import ExampleCard, ExampleOption, TermExampleRequest
from app.schemas.values import ProvenanceClass
from app.services.m3_learning.example_engine import (
    FORBIDDEN_EVALUATIVE_WORDS,
    ExampleEngine,
)
from app.services.m3_learning.glossary_service import GlossaryService
from scripts.draft_glossary import NEW_BEGINNER_TERMS, EXISTING_TERMS_PEDAGOGY, draft_glossary
from app.api.deps_auth import Principal


@pytest.fixture(scope="module")
def db_session():
    """Provides an isolated database session with draft authoring fixtures."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = session_factory()
    # Load terms from terms.yaml (creates NEW_BEGINNER_TERMS in DRAFT)
    GlossaryService.load_from_yaml(session, approve_all=False)
    # Approve existing core terms
    for tid in EXISTING_TERMS_PEDAGOGY:
        t = session.get(GlossaryTerm, tid)
        if t:
            t.status = GlossaryStatus.APPROVED
    session.commit()
    try:
        yield session
    finally:
        session.close()


# --- 1. Schema & Model Extension Tests ---


def test_schema_extension_columns_exist():
    """Verifies that all 10 pedagogical fields and audit_log exist on GlossaryTerm model."""
    cols = GlossaryTerm.__table__.columns
    expected_cols = [
        "plain_meaning",
        "why_it_matters",
        "how_to_read",
        "simple_analogy",
        "common_misconceptions",
        "limitations",
        "related_term_ids",
        "history_note",
        "example_metric_id",
        "audit_log",
    ]
    for col_name in expected_cols:
        assert col_name in cols, f"Column '{col_name}' missing from GlossaryTerm table"


def test_alembic_0016_upgrade_downgrade():
    """Tests that migration 0016 upgrade adds columns and downgrade cleanly removes them."""
    from importlib.machinery import SourceFileLoader
    from pathlib import Path
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine, inspect

    migration_path = Path(__file__).resolve().parent.parent.parent / "alembic" / "versions" / "0016_extend_glossary_schema.py"
    migration_0016 = SourceFileLoader("migration_0016", str(migration_path)).load_module()

    # In-memory test engine simulating table pre-migration
    test_engine = create_engine("sqlite:///:memory:")
    meta = MetaData()
    glossary_table = Table(
        "glossary_term",
        meta,
        Column("term_id", String(64), primary_key=True),
        Column("canonical_term", String(128), nullable=False),
        Column("definition_text", String, nullable=False),
    )
    meta.create_all(test_engine)

    # 1. Test upgrade
    with test_engine.connect() as conn:
        ctx = MigrationContext.configure(conn)
        op_obj = Operations(ctx)
        migration_0016.op = op_obj
        migration_0016.upgrade()
        conn.commit()

    insp = inspect(test_engine)
    post_upgrade_cols = {c["name"] for c in insp.get_columns("glossary_term")}
    assert "plain_meaning" in post_upgrade_cols
    assert "audit_log" in post_upgrade_cols
    assert "limitations" in post_upgrade_cols

    # 2. Test downgrade
    with test_engine.connect() as conn:
        ctx = MigrationContext.configure(conn)
        op_obj = Operations(ctx)
        migration_0016.op = op_obj
        migration_0016.downgrade()
        conn.commit()

    insp = inspect(test_engine)
    post_downgrade_cols = {c["name"] for c in insp.get_columns("glossary_term")}
    assert "plain_meaning" not in post_downgrade_cols
    assert "audit_log" not in post_downgrade_cols
    assert "limitations" not in post_downgrade_cols


# --- 2. Authoring Script & Draft Invariants ---


def test_draft_script_invariants(db_session: Session):
    """Verifies that draft script creates DRAFT only for new terms and preserves APPROVED on existing."""
    # Check that new beginner terms are in DRAFT status
    new_slugs = [t["term_id"] for t in NEW_BEGINNER_TERMS]
    draft_terms = db_session.scalars(
        select(GlossaryTerm).where(GlossaryTerm.term_id.in_(new_slugs))
    ).all()

    assert len(draft_terms) > 0, "New beginner terms not found in DB"
    for term in draft_terms:
        assert term.status == GlossaryStatus.DRAFT, f"Term '{term.term_id}' should be DRAFT, got {term.status}"
        assert term.reviewed_by is None, f"Draft term '{term.term_id}' should have reviewed_by=None"
        assert term.audit_log is not None and len(term.audit_log) > 0
        assert any(
            a.get("note") == "needs human review" or a.get("action") == "DRAFT_CREATED"
            for a in term.audit_log
        ), f"Term '{term.term_id}' audit log missing draft creation entry"

    # Verify that existing core terms are APPROVED
    pat_term = db_session.scalar(select(GlossaryTerm).where(GlossaryTerm.term_id == "pat"))
    assert pat_term is not None
    assert pat_term.status == GlossaryStatus.APPROVED
    assert pat_term.plain_meaning is not None and len(pat_term.plain_meaning) > 20


# --- 3. Admin Review & Audit Flow ---


def test_admin_approve_and_reject_flow(db_session: Session):
    """Verifies that admin approval records reviewer and timestamp, and reject sets DRAFT."""
    from app.api.v1.admin import approve_glossary_term, reject_glossary_term

    test_term_id = "bull-market"
    term = db_session.scalar(select(GlossaryTerm).where(GlossaryTerm.term_id == test_term_id))
    assert term is not None

    # Initial state is DRAFT
    assert term.status == GlossaryStatus.DRAFT

    # 1. Approve term
    approve_resp = approve_glossary_term(
        term_id=test_term_id,
        admin=Principal("lead_finance_curator", "ADMIN"),
        note="Approved after statutory SEBI review",
        db=db_session,
    )
    approved_data = approve_resp.data
    assert approved_data.status == GlossaryStatus.APPROVED
    assert approved_data.reviewed_by == "lead_finance_curator"

    # Verify audit log recorded
    assert len(approved_data.audit_log) >= 2
    latest_audit = approved_data.audit_log[-1]
    assert latest_audit["action"] == "APPROVED"
    assert latest_audit["reviewed_by"] == "lead_finance_curator"
    assert "statutory SEBI review" in latest_audit["note"]

    # 2. Reject / return to draft
    reject_resp = reject_glossary_term(
        term_id=test_term_id,
        admin=Principal("lead_finance_curator", "ADMIN"),
        note="Reverting for additional example revisions",
        db=db_session,
    )
    rejected_data = reject_resp.data
    assert rejected_data.status == GlossaryStatus.DRAFT
    latest_reject_audit = rejected_data.audit_log[-1]
    assert latest_reject_audit["action"] == "REJECTED"


# --- 4. Public Endpoints Serve APPROVED Only ---


def test_public_term_endpoints_guard(db_session: Session):
    """Verifies that public term endpoints return 404 for unapproved DRAFT terms."""
    from app.api.v1.terms import get_term_detail

    # 1. Approved term returns 200
    approved_resp = get_term_detail("pat-margin", db=db_session)
    assert approved_resp.data.term_id == "pat-margin"
    assert approved_resp.data.status == GlossaryStatus.APPROVED

    # 2. Draft term returns 404
    with pytest.raises(Exception) as exc_info:
        get_term_detail("bear-market", db=db_session)
    assert "404" in str(exc_info.value) or "not yet approved" in str(exc_info.value)


# --- 5. Known-Answer Tests across 8 Fixtures ---


def test_known_answer_1_verified_filing(db_session: Session):
    """Fixture 1: Verified M1 company (Waaree Energies PAT Margin)."""
    card = ExampleEngine.build_example(
        session=db_session,
        term_id="pat-margin",
        instrument_id="WAAREE",
    )
    assert not card.is_synthetic
    assert card.provenance_badge == "FILING_VERIFIED"
    assert card.example_label == "Actual company data"
    assert card.result_value == Decimal("11.18")
    assert card.result_unit == "PERCENT"

    # Verify inputs carry FILING_VERIFIED and evidence chips
    rev_in = card.inputs["revenue_from_operations"]
    pat_in = card.inputs["pat_net_profit"]
    assert rev_in.value == Decimal("11398.33")
    assert rev_in.provenance_class == ProvenanceClass.FILING_VERIFIED
    assert len(rev_in.evidence_ids) > 0
    assert pat_in.value == Decimal("1274.38")
    assert pat_in.provenance_class == ProvenanceClass.FILING_VERIFIED
    assert len(pat_in.evidence_ids) > 0

    # Arithmetic steps
    assert len(card.calculation_steps) == 2
    assert "(1274.38 / 11398.33) * 100" in card.calculation_steps[0].result


def test_known_answer_2_provider_only(db_session: Session):
    """Fixture 2: Provider-only stock (TCS PAT Margin)."""
    card = ExampleEngine.build_example(
        session=db_session,
        term_id="pat-margin",
        instrument_id="TCS",
    )
    assert not card.is_synthetic
    assert card.provenance_badge == "PROVIDER_REPORTED"
    assert card.result_value == Decimal("19.06")

    # Inputs carry PROVIDER_REPORTED with empty evidence IDs
    rev_in = card.inputs["revenue_from_operations"]
    assert rev_in.provenance_class == ProvenanceClass.PROVIDER_REPORTED
    assert len(rev_in.evidence_ids) == 0


def test_known_answer_3_mixed_provenance(db_session: Session):
    """Fixture 3: Mixed provenance (Waaree P/E ratio: market price + filing EPS)."""
    card = ExampleEngine.build_example(
        session=db_session,
        term_id="pe-ratio",
        instrument_id="WAAREE",
    )
    assert not card.is_synthetic
    # Weakest input wins: Price is PROVIDER_REPORTED, EPS is FILING_VERIFIED -> top is PROVIDER_REPORTED
    assert card.provenance_badge == "PROVIDER_REPORTED"
    assert card.result_value == Decimal("50.20")  # 2450.00 / 48.80 = 50.2049 -> 50.20
    assert card.result_unit == "RATIO"


def test_known_answer_4_synthetic_baseline(db_session: Session):
    """Fixture 4: Synthetic baseline when instrument_id is omitted."""
    card = ExampleEngine.build_example(
        session=db_session,
        term_id="pat-margin",
        instrument_id=None,
    )
    assert card.is_synthetic
    assert card.example_label == "Synthetic example, not company data"
    assert card.provenance_badge == "SYNTHETIC"
    assert card.result_value == Decimal("8.00")
    assert card.inputs["revenue_from_operations"].value == Decimal("1000.00")
    assert card.inputs["pat_net_profit"].value == Decimal("80.00")


def test_known_answer_5_missing_input_note(db_session: Session):
    """Fixture 5: Missing input shows explicit note, never zeros."""
    card = ExampleEngine.build_example(
        session=db_session,
        term_id="pat-margin",
        instrument_id="PREMIER",
    )
    # Check historical trend where FY2022 is missing
    missing_pt = next((pt for pt in card.historical_trend if pt.period == "FY2022"), None)
    assert missing_pt is not None
    assert not missing_pt.is_available
    assert missing_pt.value is None  # Never substituted with zero
    assert "not available" in missing_pt.unavailable_reason.lower()


def test_known_answer_6_negative_earnings_not_meaningful(db_session: Session):
    """Fixture 6: Negative earnings produces 'not meaningful' on P/E ratio."""
    card = ExampleEngine.build_example(
        session=db_session,
        term_id="pe-ratio",
        instrument_id="LOSSMAKER",
    )
    assert not card.is_meaningful
    assert card.result_value is None
    assert "negative" in card.not_meaningful_reason.lower()
    assert "not meaningful" in card.not_meaningful_reason.lower()


def test_known_answer_7_bank_sector_not_comparable(db_session: Session):
    """Fixture 7: Financial sector exclusion (HDFC Bank Debt-to-Equity)."""
    card = ExampleEngine.build_example(
        session=db_session,
        term_id="debt-to-equity",
        instrument_id="HDFCBANK",
    )
    assert not card.is_comparable
    assert not card.is_meaningful
    assert card.result_value is None
    assert "banking and nbfc" in card.not_meaningful_reason.lower()


def test_known_answer_8_multi_period_trend_and_templates(db_session: Session):
    """Fixture 8: Multi-period trend and template reading sentences."""
    card = ExampleEngine.build_example(
        session=db_session,
        term_id="pat-margin",
        instrument_id="WAAREE",
    )
    # 3 periods in trend
    assert len(card.historical_trend) == 3
    fy24_pt = next(pt for pt in card.historical_trend if pt.period == "FY2024")
    fy23_pt = next(pt for pt in card.historical_trend if pt.period == "FY2023")
    assert fy24_pt.value == Decimal("11.18")
    assert fy23_pt.value == Decimal("7.41")  # 500.28 / 6750.87 * 100 = 7.4106 -> 7.41

    # Reading sentence includes exact numbers
    reading_joined = " ".join(card.reading_sentences)
    assert "11.18" in reading_joined
    assert "7.41" in reading_joined or "FY2023" in reading_joined


# --- 6. Neutral Vocabulary Test ---


def test_template_sentences_contain_no_evaluative_words(db_session: Session):
    """Verifies that no reading sentence or interpretation contains forbidden words."""
    for term_id in ("pat-margin", "debt-to-equity", "pe-ratio"):
        for inst in (None, "WAAREE", "TCS", "HDFCBANK"):
            card = ExampleEngine.build_example(session=db_session, term_id=term_id, instrument_id=inst)
            text_to_check = card.reading_sentences + [card.interpretation]
            for sentence in text_to_check:
                tokens = set(re.findall(r"\b[a-z_]+\b", sentence.lower()))
                violations = tokens.intersection(FORBIDDEN_EVALUATIVE_WORDS)
                assert not violations, f"Sentence contained forbidden words {violations}: '{sentence}'"


# --- 7. Stock Options Suggester ---


def test_get_example_options(db_session: Session):
    """Verifies that get_example_options returns verified stocks + synthetic default."""
    options = ExampleEngine.get_example_options(db_session, "pat-margin")
    assert len(options) >= 3
    # Synthetic option is present
    synth_opt = next((o for o in options if o.is_synthetic), None)
    assert synth_opt is not None
    assert synth_opt.provenance_badge == "SYNTHETIC"

    # M1 verified option is present
    verified_opt = next((o for o in options if o.provenance_badge == "FILING_VERIFIED"), None)
    assert verified_opt is not None
    assert "Waaree" in verified_opt.display_name


# --- 8. Pure Decimal Arithmetic & Float Grep Test ---


def test_pure_decimal_arithmetic_float_grep():
    """Grep test ensuring no float conversion exists in example engine calculation logic."""
    import app.services.m3_learning.example_engine as eng_mod

    source = inspect.getsource(eng_mod)
    # Check that calculation code does not use float(...)
    matches = re.findall(r"\bfloat\s*\(", source)
    assert len(matches) == 0, f"Found float(...) usage in example_engine.py: {matches}"
