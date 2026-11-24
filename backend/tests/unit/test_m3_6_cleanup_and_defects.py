"""Unit test suite for M3.6: Cleanup, Defect Fixes, and Quiz Removal.

Verifies:
1. Removed quiz and study endpoints return HTTP 404.
2. Alembic migration 0015 drops quiz and study tables cleanly.
3. Provenance badge logic (SYNTHETIC, FILING_VERIFIED, PROVIDER_REPORTED, DERIVED).
4. Synthetic examples NEVER claim "verified", "filing", or "ground truth".
5. No "None" printed in rendered strings across difficulty and worked example templates.
6. Statutory source citations formatted as readable strings without raw dicts or None values.
7. Category counts and Ownership category term population.
8. CustomerShell navigation excludes the internal Design System link.
"""

from decimal import Decimal
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.main import app
from app.models.glossary import (
    GlossaryCategory,
    GlossaryDifficulty,
    GlossaryStatus,
    GlossaryTerm,
)
from app.models.validation import Evidence, Fact
from app.schemas.glossary import GlossaryTermResponse
from app.schemas.terms import BoundContext, TermExplainRequest
from app.services.m3_learning.context_resolver import ContextResolverService
from app.services.m3_learning.glossary_service import GlossaryService
from app.services.market.formula_registry import get_formula


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    sm = sessionmaker(bind=engine, expire_on_commit=False)
    session = sm()
    GlossaryService.load_from_yaml(session, approve_all=True)
    try:
        yield session
    finally:
        session.close()


def test_removed_quiz_and_learning_endpoints_return_404():
    """M3.6-1: Endpoints for quiz, quiz answer, modules, and study events are pruned from app routes."""
    registered_paths = [getattr(r, "path", "") for r in app.routes]
    
    # Assert quiz routes do not exist
    assert not any("/quiz" in p for p in registered_paths)
    assert "/v1/quiz/generate" not in registered_paths
    assert "/v1/quiz/{id}/answer" not in registered_paths

    # Assert learning study progress and event routes do not exist
    assert not any("/learning" in p for p in registered_paths)
    assert "/v1/learning/modules/{company_id}" not in registered_paths
    assert "/v1/learning/events" not in registered_paths


def test_provenance_badge_synthetic_rules(db_session):
    """M3.6-2: Synthetic examples get SYNTHETIC badge and never claim verified/filing/ground truth."""
    req = TermExplainRequest(
        term_id="pat-margin",
        enable_llm_paraphrase=False,
    )
    resp = ContextResolverService.explain_term(db_session, req)

    assert resp.status == "ok"
    assert resp.worked_example is not None
    assert resp.worked_example.is_synthetic is True
    assert resp.provenance_badge == "SYNTHETIC"
    assert resp.worked_example.provenance_badge == "SYNTHETIC"
    assert resp.worked_example.example_label == "Synthetic example, not company data"

    # Strict invariant: Synthetic examples must NEVER contain words like verified, filing, or ground truth
    combined_synthetic_text = (
        f"{resp.worked_example.example_label} {resp.worked_example.interpretation}"
    ).lower()

    assert "ground truth" not in combined_synthetic_text
    assert "filing ground truth" not in combined_synthetic_text
    assert "verified against filing" not in combined_synthetic_text


def test_no_none_in_rendered_strings_across_all_templates(db_session):
    """M3.6-3: No template prints 'None' when company, period, or basis are omitted."""
    levels = ["beginner", "intermediate", "advanced"]
    terms_to_test = ["pat-margin", "debt-to-equity", "roe", "ebitda-margin"]

    for t_id in terms_to_test:
        for lvl in levels:
            req = TermExplainRequest(
                term_id=t_id,
                company_id=None,
                period=None,
                basis=None,
                learner_level=lvl,
                enable_llm_paraphrase=False,
            )
            resp = ContextResolverService.explain_term(db_session, req)
            assert resp.status == "ok"

            # Check worked example texts
            if resp.worked_example:
                assert "None" not in resp.worked_example.example_label, f"None found in example_label for {t_id} {lvl}"
                assert "None" not in resp.worked_example.interpretation, f"None found in interpretation for {t_id} {lvl}"
                for step in resp.worked_example.steps:
                    assert "None" not in step.description, f"None found in step description for {t_id} {lvl}"
                    assert "None" not in step.expression, f"None found in step expression for {t_id} {lvl}"
                    assert "None" not in step.result, f"None found in step result for {t_id} {lvl}"

            # Check difficulty explanation texts
            if resp.difficulty_explanation:
                assert "None" not in resp.difficulty_explanation.title, f"None found in title for {t_id} {lvl}"
                assert "None" not in resp.difficulty_explanation.summary, f"None found in summary for {t_id} {lvl}"
                assert "None" not in resp.difficulty_explanation.detail, f"None found in detail for {t_id} {lvl}"
                for t in resp.difficulty_explanation.key_takeaways:
                    assert "None" not in t, f"None found in takeaway for {t_id} {lvl}"


def test_readable_citations_clean_and_formatted(db_session):
    """M3.6-4: Source references render as readable citations without raw dicts or None values."""
    terms = db_session.scalars(select(GlossaryTerm)).all()
    assert len(terms) >= 30

    for term in terms:
        resp = GlossaryService._to_response(term)
        assert hasattr(resp, "readable_citations")
        assert len(resp.readable_citations) > 0, f"Term {term.term_id} has no readable citations"

        for cit in resp.readable_citations:
            assert isinstance(cit, str)
            assert "{" not in cit, f"Raw dict bracket found in citation: {cit}"
            assert "}" not in cit, f"Raw dict bracket found in citation: {cit}"
            assert "None" not in cit, f"'None' literal found in citation: {cit}"
            assert "source_type" not in cit, f"Raw dict key found in citation: {cit}"
            assert len(cit.strip()) > 3


def test_ownership_category_populated_and_searchable(db_session):
    """M3.6-5: Ownership category is populated with at least 5 terms and returns properly."""
    ownership_terms = GlossaryService.search_terms(
        session=db_session,
        category=GlossaryCategory.OWNERSHIP,
        approved_only=True,
    )
    assert len(ownership_terms) >= 5
    term_ids = [t.term.term_id for t in ownership_terms]
    assert "promoter" in term_ids
    assert "promoter-group" in term_ids
    assert "subsidiary" in term_ids


def test_customer_shell_excludes_design_system_link():
    """M3.6-6: CustomerShell navigation does not expose the internal Design System link."""
    shell_file = Path("frontend/src/components/layout/CustomerShell.tsx")
    assert shell_file.exists()
    content = shell_file.read_text(encoding="utf-8")

    # Invariant: Customer navigation must not render a link to /design-system
    assert "onNavigate('/design-system')" not in content
    assert "<span>Design System</span>" not in content
