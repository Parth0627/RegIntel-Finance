"""Unit and acceptance tests for Module 3.1: Curated Glossary.

Verifies:
- M3.1-a: 30-50 curated terms loaded idempotently into database.
- M3.1-b: Lookups by primary ID and aliases work deterministically.
- M3.1-c: A TODO report lists all terms lacking external source citations.
- M3.1-d: Strict approval filter (only APPROVED terms served to learners).
- Formula integrity: Every referenced formula_id exists in the M2 formula registry.
- Schema validation: terms.yaml conforms strictly to Pydantic definitions.
"""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker
import yaml

from app.db.base import Base
from app.main import app
from app.models.glossary import (
    GlossaryCategory,
    GlossaryDifficulty,
    GlossaryStatus,
    GlossaryTerm,
)
from app.schemas.glossary import (
    GlossaryTermsYamlFile,
    GlossaryTermYamlItem,
)
from app.services.m3_learning.glossary_service import (
    DEFAULT_TERMS_YAML_PATH,
    GlossaryService,
)
from app.services.market.formula_registry import FORMULA_REGISTRY

TODO_REPORT_PATH = (
    Path(__file__).resolve().parent.parent.parent.parent / "docs" / "GLOSSARY_TODO.md"
)


@pytest.fixture
def db_session():
    """Isolated SQLite in-memory database with schema."""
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


# ---------------------------------------------------------------------------
# Test 1: YAML Schema Validation & Term Count
# ---------------------------------------------------------------------------

def test_terms_yaml_pydantic_schema_validation():
    """M3.1-a: Validates data/glossary/terms.yaml against Pydantic schema."""
    assert DEFAULT_TERMS_YAML_PATH.exists(), f"terms.yaml not found at {DEFAULT_TERMS_YAML_PATH}"

    with open(DEFAULT_TERMS_YAML_PATH, "r", encoding="utf-8") as f:
        raw_data = yaml.safe_load(f)

    validated_file = GlossaryTermsYamlFile.model_validate(raw_data)
    terms = validated_file.terms

    # Check terms count (expanded in M3.7 to include beginner market terms)
    assert 30 <= len(terms) <= 100, f"Expected 30-100 terms, got {len(terms)}"

    term_ids = set()
    canonical_terms = set()
    for t in terms:
        # Check uniqueness of IDs and canonical names
        assert t.term_id not in term_ids, f"Duplicate term_id '{t.term_id}'"
        assert t.canonical_term not in canonical_terms, f"Duplicate canonical_term '{t.canonical_term}'"
        term_ids.add(t.term_id)
        canonical_terms.add(t.canonical_term)

        # Validate non-trivial definitions
        assert len(t.definition_text) >= 20
        assert t.category in GlossaryCategory
        assert t.difficulty in GlossaryDifficulty


# ---------------------------------------------------------------------------
# Test 2: Formula Registry Referential Integrity
# ---------------------------------------------------------------------------

def test_formula_id_integrity_with_m2_registry():
    """Verifies that every formula_id referenced in terms.yaml exists in the M2 Formula Registry."""
    with open(DEFAULT_TERMS_YAML_PATH, "r", encoding="utf-8") as f:
        raw_data = yaml.safe_load(f)

    validated_file = GlossaryTermsYamlFile.model_validate(raw_data)
    terms_with_formula = [t for t in validated_file.terms if t.formula_id is not None]

    assert len(terms_with_formula) >= 8, f"Expected at least 8 formulaic terms, got {len(terms_with_formula)}"

    missing_formulas = []
    for t in terms_with_formula:
        if t.formula_id not in FORMULA_REGISTRY:
            missing_formulas.append((t.term_id, t.formula_id))

    assert len(missing_formulas) == 0, f"Terms reference non-existent formulas: {missing_formulas}"


# ---------------------------------------------------------------------------
# Test 3: Idempotent Loader
# ---------------------------------------------------------------------------

def test_idempotent_yaml_loader(db_session: Session):
    """Verifies that loading terms.yaml multiple times is safe and produces no duplicates."""
    count_1 = GlossaryService.load_from_yaml(db_session)
    assert 30 <= count_1 <= 100

    db_count_1 = db_session.scalar(select(text("count(*)")).select_from(GlossaryTerm))
    assert db_count_1 == count_1

    # Reload again
    count_2 = GlossaryService.load_from_yaml(db_session)
    assert count_2 == count_1

    db_count_2 = db_session.scalar(select(text("count(*)")).select_from(GlossaryTerm))
    assert db_count_2 == count_1


# ---------------------------------------------------------------------------
# Test 4: Approved-Only Filter for Learners
# ---------------------------------------------------------------------------

def test_approved_only_filter_for_learners(db_session: Session):
    """Verifies that unapproved DRAFT terms are strictly hidden from public learner queries."""
    # 1. Load terms in default DRAFT status
    GlossaryService.load_from_yaml(db_session, approve_all=False)

    # Learner query (approved_only=True default) -> 0 results
    learner_results = GlossaryService.search_terms(db_session, approved_only=True)
    assert len(learner_results) == 0

    # Direct get of draft term by learner -> None
    learner_term = GlossaryService.get_term(db_session, "pat", approved_only=True)
    assert learner_term is None

    # Admin query (approved_only=False) -> sees all 40 terms
    admin_results = GlossaryService.search_terms(db_session, approved_only=False)
    assert len(admin_results) >= 30

    # 2. Approve one term ("pat")
    pat_term = db_session.scalar(select(GlossaryTerm).where(GlossaryTerm.term_id == "pat"))
    pat_term.status = GlossaryStatus.APPROVED
    pat_term.reviewed_by = "lead-reviewer"
    db_session.commit()

    # Learner now sees only the single approved term
    learner_results_after = GlossaryService.search_terms(db_session, approved_only=True)
    assert len(learner_results_after) == 1
    assert learner_results_after[0].term.term_id == "pat"

    # Approving all terms allows full catalog access
    GlossaryService.load_from_yaml(db_session, approve_all=True)
    all_approved = GlossaryService.search_terms(db_session, approved_only=True, limit=count_terms_in_yaml())
    assert len(all_approved) == count_terms_in_yaml()


def count_terms_in_yaml() -> int:
    with open(DEFAULT_TERMS_YAML_PATH, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return len(data["terms"])


# ---------------------------------------------------------------------------
# Test 5: Exact Alias Resolution
# ---------------------------------------------------------------------------

def test_alias_resolution(db_session: Session):
    """M3.1-b: Verifies lookups by primary ID and varied aliases."""
    GlossaryService.load_from_yaml(db_session, approve_all=True)

    test_cases = [
        # (query, expected_term_id, expected_canonical)
        ("pat", "pat", "Profit After Tax (PAT)"),
        ("PAT", "pat", "Profit After Tax (PAT)"),
        ("Net Profit", "pat", "Profit After Tax (PAT)"),
        ("Net Income", "pat", "Profit After Tax (PAT)"),
        ("EBITDA", "ebitda", "Operating EBITDA"),
        ("Topline", "revenue-from-operations", "Revenue from Operations"),
        ("D/E Ratio", "debt-to-equity", "Debt-to-Equity Ratio"),
        ("Gearing Ratio", "debt-to-equity", "Debt-to-Equity Ratio"),
        ("DRHP", "drhp", "Draft Red Herring Prospectus (DRHP)"),
        ("RHP", "rhp", "Red Herring Prospectus (RHP)"),
        ("Red Herring", "rhp", "Red Herring Prospectus (RHP)"),
        ("OFS", "offer-for-sale", "Offer for Sale (OFS)"),
        ("Fresh Issue", "fresh-issue", "Fresh Issue of Shares"),
        ("Use of Proceeds", "objects-of-the-issue", "Objects of the Issue"),
        ("M-Cap", "market-capitalization", "Market Capitalization"),
        ("P/E Ratio", "pe-ratio", "Price-to-Earnings Ratio (P/E)"),
        ("Earnings Multiple", "pe-ratio", "Price-to-Earnings Ratio (P/E)"),
    ]

    for q, expected_id, expected_canonical in test_cases:
        res = GlossaryService.get_term(db_session, q, approved_only=True)
        assert res is not None, f"Failed to resolve alias '{q}'"
        assert res.term_id == expected_id, f"Query '{q}' resolved to '{res.term_id}', expected '{expected_id}'"
        assert res.canonical_term == expected_canonical


# ---------------------------------------------------------------------------
# Test 6: Ranked BM25 Candidate Retrieval
# ---------------------------------------------------------------------------

def test_ranked_bm25_candidate_retrieval(db_session: Session):
    """Verifies that search queries return relevant candidates ranked by score."""
    GlossaryService.load_from_yaml(db_session, approve_all=True)

    # 1. Searching "operating profit" should rank EBIT and EBITDA at the top
    op_results = GlossaryService.search_terms(db_session, query="operating profit", approved_only=True)
    assert len(op_results) >= 2
    top_ids = [r.term.term_id for r in op_results[:3]]
    assert "operating-profit" in top_ids or "ebitda" in top_ids

    # 2. Searching "promoter relatives" should return Promoter Group
    prom_results = GlossaryService.search_terms(db_session, query="promoter relatives", approved_only=True)
    assert len(prom_results) >= 1
    assert any(r.term.term_id == "promoter-group" for r in prom_results[:2])

    # 3. Category filtering
    ipo_results = GlossaryService.search_terms(
        db_session, category=GlossaryCategory.IPO, approved_only=True
    )
    assert len(ipo_results) >= 8
    assert all(r.term.category == GlossaryCategory.IPO for r in ipo_results)


# ---------------------------------------------------------------------------
# Test 7: TODO Report Contains Unverified Terms
# ---------------------------------------------------------------------------

def test_todo_report_contains_unverified_terms():
    """M3.1-c: Verifies that terms lacking sources are documented in docs/GLOSSARY_TODO.md."""
    assert TODO_REPORT_PATH.exists(), f"TODO report not found at {TODO_REPORT_PATH}"
    report_content = TODO_REPORT_PATH.read_text(encoding="utf-8")

    with open(DEFAULT_TERMS_YAML_PATH, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    unverified_terms = [t["term_id"] for t in data["terms"] if not t.get("source_refs")]
    if unverified_terms:
        for tid in unverified_terms:
            assert f"`{tid}`" in report_content or tid in report_content, (
                f"Term '{tid}' lacks source_refs in terms.yaml but is missing from docs/GLOSSARY_TODO.md"
            )
    else:
        # All terms have been audited and verified with authoritative sources
        assert "100%" in report_content or "All" in report_content or "verified" in report_content.lower()


# ---------------------------------------------------------------------------
# Test 8: REST API Endpoints with Response Envelope
# ---------------------------------------------------------------------------

def test_api_endpoints(db_session: Session):
    """Verifies public FastAPI routes GET /v1/glossary and GET /v1/glossary/{term_id}."""
    GlossaryService.load_from_yaml(db_session, approve_all=True)

    from app.api.v1.glossary import get_glossary_term, search_glossary
    from fastapi import HTTPException

    # 1. List / search endpoint
    res = search_glossary(query="PAT", db=db_session)
    assert res.status == "ok"
    assert len(res.data) >= 1
    assert res.data[0].term.term_id == "pat"

    # 2. Detail endpoint by term_id
    detail = get_glossary_term(term_id="pat", db=db_session)
    assert detail.status == "ok"
    assert detail.data.canonical_term == "Profit After Tax (PAT)"
    assert detail.data.formula is not None
    assert detail.data.formula.formula_id == "formula_pat_margin_v1"

    # 3. Detail endpoint by alias
    alias_res = get_glossary_term(term_id="D/E Ratio", db=db_session)
    assert alias_res.status == "ok"
    assert alias_res.data.term_id == "debt-to-equity"

    # 4. Unknown term -> 404 HTTPException
    with pytest.raises(HTTPException) as exc_info:
        get_glossary_term(term_id="non-existent-xyz", db=db_session)
    assert exc_info.value.status_code == 404
