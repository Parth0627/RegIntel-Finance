"""Glossary admin: editing terms, the approval guard against placeholder text, cleaner draft names."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_sync_db
from app.main import app
from app.models.chat import UnknownTerm
from app.models.glossary import GlossaryTerm
from app.services.m3_learning.chatbot_service import ChatbotService
from app.services.m3_learning.glossary_editing import clean_term_name
from tests.conftest import admin_auth_headers, user_auth_headers

ADMIN = admin_auth_headers("glossary-admin")

GOOD = {
    "canonical_term": "Cup and Handle Pattern",
    "category": "technical",
    "difficulty": "beginner",
    "definition_text": "A price-chart shape: a rounded dip and recovery (the cup), then a short, shallow drift (the handle).",
    "plain_meaning": "Like a tea cup seen from the side: the price dips, climbs back slowly, pauses, and ends near its earlier high.",
    "why_it_matters": "Chart readers use it to describe how a price moved over weeks or months.",
    "how_to_read": "Look for a smooth rounded bottom and a handle that is smaller and shorter than the cup.",
    "limitations": "It describes past prices only; it is not a forecast and says nothing about the business.",
    "aliases": ["cup-and-handle", "cup with handle", "cup-and-handle"],
    "common_misconceptions": ["Spotting the pattern means the price will rise."],
}


@pytest.fixture
def db() -> Generator[Session, None, None]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as s:
        yield s
    engine.dispose()


@pytest.fixture
def api(db: Session) -> Generator[TestClient, None, None]:
    def override() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_sync_db] = override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _draft(db: Session, text: str = "explain cup and handle chart pattern.") -> GlossaryTerm:
    record = UnknownTerm(term_text=text, count=17, status="PENDING")
    db.add(record)
    db.commit()
    return ChatbotService.draft_unknown_term(db, record.id, reviewer_id="glossary-admin")


@pytest.mark.parametrize(
    "raw, clean",
    [
        ("explain cup and handle chart pattern.", "cup and handle chart pattern"),
        ("What is a P/E ratio?", "P/E ratio"),
        ("define EBITDA", "EBITDA"),
        ("tell me about bollinger bands", "bollinger bands"),
        ("what does ROCE mean", "ROCE"),
        ("RSI", "RSI"),
    ],
)
def test_clean_term_name(raw: str, clean: str) -> None:
    assert clean_term_name(raw) == clean


def test_draft_uses_the_term_not_the_question(db: Session) -> None:
    term = _draft(db)
    assert term.term_id == "cup-and-handle-chart-pattern"
    assert term.canonical_term == "Cup and handle chart pattern"


def test_placeholder_draft_cannot_be_approved(api: TestClient, db: Session) -> None:
    term = _draft(db)
    res = api.post(f"/v1/admin/glossary/terms/{term.term_id}/approve", headers=ADMIN)
    assert res.status_code == 422
    body = res.json()["data"]
    assert body["error_code"] == "TERM_INCOMPLETE"
    assert set(body["details"]["fields"]) == {"definition", "plain meaning", "why it matters", "how to read it", "limitations"}
    assert db.get(GlossaryTerm, term.term_id).status.value == "DRAFT"


def test_edit_then_approve(api: TestClient, db: Session) -> None:
    term = _draft(db)
    res = api.patch(f"/v1/admin/glossary/terms/{term.term_id}", json=GOOD, headers=ADMIN)
    assert res.status_code == 200, res.text
    data = res.json()["data"]
    assert data["canonical_term"] == "Cup and Handle Pattern"
    assert data["category"] == "technical"
    assert data["aliases"] == ["cup-and-handle", "cup with handle"]  # duplicates dropped
    assert data["audit_log"][-1]["action"] == "EDITED"
    assert "definition" in data["audit_log"][-1]["note"]

    approved = api.post(f"/v1/admin/glossary/terms/{term.term_id}/approve", headers=ADMIN)
    assert approved.status_code == 200 and approved.json()["data"]["status"] == "APPROVED"
    # Fixing a typo on an approved term keeps it approved
    fixed = api.patch(f"/v1/admin/glossary/terms/{term.term_id}", json={"simple_analogy": "A tea cup."}, headers=ADMIN)
    assert fixed.json()["data"]["status"] == "APPROVED"


def test_edit_validation(api: TestClient, db: Session) -> None:
    term = _draft(db)
    other = _draft(db, "what is EBITDA?")
    url = f"/v1/admin/glossary/terms/{term.term_id}"
    clash = api.patch(url, json={"canonical_term": other.canonical_term.upper()}, headers=ADMIN)
    assert clash.status_code == 409 and clash.json()["data"]["error_code"] == "TERM_NAME_TAKEN"
    assert api.patch(url, json={"category": "astrology"}, headers=ADMIN).status_code == 422
    assert api.patch(url, json={"definition_text": "   "}, headers=ADMIN).status_code == 422
    assert api.patch("/v1/admin/glossary/terms/no-such-term", json={"limitations": "x"}, headers=ADMIN).status_code == 404
    assert api.patch(url, json={"limitations": "x"}, headers=user_auth_headers("a-customer")).status_code == 403
    assert api.patch(url, json={"limitations": "x"}).status_code == 401
