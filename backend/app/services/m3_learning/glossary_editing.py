"""Editing glossary terms in the admin console (drafts from the unknown-terms queue and fixes to
approved terms), plus the checks that stop placeholder text from reaching learners."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.glossary import GlossaryCategory, GlossaryDifficulty, GlossaryTerm

# Text the automatic draft puts in; a term containing any of these cannot be approved
PLACEHOLDER_MARKERS = ("draft definition for", "draft explanation for", "needs editorial curation", "pending review")
REQUIRED_FIELDS = ("definition_text", "plain_meaning", "why_it_matters", "how_to_read", "limitations")
TEXT_FIELDS = (
    "definition_text",
    "plain_meaning",
    "why_it_matters",
    "how_to_read",
    "simple_analogy",
    "limitations",
    "history_note",
)
LIST_FIELDS = ("aliases", "common_misconceptions")
FIELD_LABELS = {
    "canonical_term": "name",
    "definition_text": "definition",
    "plain_meaning": "plain meaning",
    "why_it_matters": "why it matters",
    "how_to_read": "how to read it",
    "simple_analogy": "simple analogy",
    "limitations": "limitations",
    "history_note": "history note",
    "aliases": "other names",
    "common_misconceptions": "common misconceptions",
    "category": "category",
    "difficulty": "level",
}

# Question words learners type around a term ("explain cup and handle chart pattern.")
_LEADING = re.compile(
    r"^(please\s+)?(can you\s+)?(explain|define|describe|what\s+(is|are|does)(\s+(a|an|the))?|"
    r"meaning\s+of|tell\s+me\s+about|how\s+does|how\s+do\s+i\s+read)\s+",
    re.IGNORECASE,
)


def clean_term_name(text: str) -> str:
    """'explain cup and handle chart pattern.' -> 'cup and handle chart pattern'."""
    name = (text or "").strip()
    for _ in range(2):
        name = _LEADING.sub("", name).strip()
    name = re.sub(r"\s+(mean|means|meaning)$", "", name, flags=re.IGNORECASE)
    name = name.strip(" ?.!,;:\"'")
    return re.sub(r"\s+", " ", name)


def placeholder_problems(term: GlossaryTerm) -> list[str]:
    """Fields that are empty or still contain draft placeholder text."""
    problems = []
    for field in REQUIRED_FIELDS:
        value = (getattr(term, field) or "").strip()
        if not value or any(m in value.lower() for m in PLACEHOLDER_MARKERS):
            problems.append(FIELD_LABELS[field])
    return problems


def update_term(session: Session, term_id: str, changes: dict[str, Any], editor_id: str) -> GlossaryTerm:
    term = session.get(GlossaryTerm, term_id)
    if term is None:
        raise NotFoundError("Glossary term not found.", code="TERM_NOT_FOUND")

    changed: list[str] = []
    if "canonical_term" in changes and changes["canonical_term"] is not None:
        name = re.sub(r"\s+", " ", str(changes["canonical_term"])).strip()
        if not 2 <= len(name) <= 128:
            raise ValidationError("The name must be 2 to 128 characters.", code="INVALID_TERM_NAME")
        clash = session.scalar(
            select(GlossaryTerm.term_id).where(
                func.lower(GlossaryTerm.canonical_term) == name.lower(), GlossaryTerm.term_id != term.term_id
            )
        )
        if clash:
            raise ConflictError(f'Another term is already called "{name}".', code="TERM_NAME_TAKEN")
        if name != term.canonical_term:
            term.canonical_term = name
            changed.append("canonical_term")

    for field in TEXT_FIELDS:
        if field in changes and changes[field] is not None:
            value = str(changes[field]).strip() or None
            if field == "definition_text" and not value:
                raise ValidationError("The definition can't be empty.", code="DEFINITION_REQUIRED")
            if value and len(value) > 4000:
                raise ValidationError(f"The {FIELD_LABELS[field]} is too long (4,000 characters at most).", code="TEXT_TOO_LONG")
            if value != getattr(term, field):
                setattr(term, field, value)
                changed.append(field)

    for field in LIST_FIELDS:
        if field in changes and changes[field] is not None:
            items = [re.sub(r"\s+", " ", str(v)).strip() for v in changes[field]]
            items = [v for v in dict.fromkeys(items) if v][:20]
            if items != list(getattr(term, field) or []):
                setattr(term, field, items)
                changed.append(field)

    if changes.get("category") is not None:
        try:
            category = GlossaryCategory(changes["category"])
        except ValueError as exc:
            raise ValidationError("Unknown category.", code="INVALID_CATEGORY") from exc
        if category != term.category:
            term.category = category
            changed.append("category")
    if changes.get("difficulty") is not None:
        try:
            difficulty = GlossaryDifficulty(changes["difficulty"])
        except ValueError as exc:
            raise ValidationError("Unknown level.", code="INVALID_DIFFICULTY") from exc
        if difficulty != term.difficulty:
            term.difficulty = difficulty
            changed.append("difficulty")

    if changed:
        now = datetime.now(UTC)
        term.updated_at = now
        term.audit_log = [
            *(term.audit_log or []),
            {
                "action": "EDITED",
                "reviewed_by": editor_id,
                "timestamp": now.isoformat(),
                "note": "Changed: " + ", ".join(FIELD_LABELS[f] for f in changed),
            },
        ]
        session.commit()
        session.refresh(term)
    return term
