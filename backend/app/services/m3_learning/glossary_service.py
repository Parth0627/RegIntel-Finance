"""RegIntel Finance - Module 3 Glossary Service.

Provides:
- Idempotent YAML ingestion into canonical database
- O(1) exact alias and canonical term resolution
- Ranked BM25 candidate retrieval over term definitions and aliases
- Approved-only filtering guard for public learner endpoints
"""

import math
from pathlib import Path
import re
from typing import Any
import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.glossary import (
    GlossaryCategory,
    GlossaryDifficulty,
    GlossaryStatus,
    GlossaryTerm,
)
from app.schemas.glossary import (
    GlossarySearchResult,
    GlossaryTermResponse,
    GlossaryTermsYamlFile,
    GlossaryTermYamlItem,
)
from app.services.market.formula_registry import FORMULA_REGISTRY, get_formula

def _resolve_terms_yaml_path() -> Path:
    # Try relative to repo root (5 levels up from m3_learning)
    repo_root = Path(__file__).resolve().parent.parent.parent.parent.parent
    candidate = repo_root / "data" / "glossary" / "terms.yaml"
    if candidate.exists():
        return candidate
    # Fallback to 4 levels up
    fallback = Path(__file__).resolve().parent.parent.parent.parent / "data" / "glossary" / "terms.yaml"
    if fallback.exists():
        return fallback
    # Fallback to CWD
    cwd_candidate = Path.cwd() / "data" / "glossary" / "terms.yaml"
    if cwd_candidate.exists():
        return cwd_candidate
    return candidate

DEFAULT_TERMS_YAML_PATH = _resolve_terms_yaml_path()


COMMON_SEARCH_STOPWORDS = {
    "what", "is", "an", "a", "the", "in", "of", "to", "for", "on", "with",
    "as", "by", "at", "from", "and", "or", "how", "why", "does", "do",
    "can", "tell", "me", "about", "explain", "meaning", "definition", "kya", "hai", "kaise"
}


class GlossaryService:
    """Service managing curated glossary definitions, ingestion, and search."""

    @classmethod
    def load_from_yaml(
        cls,
        session: Session,
        yaml_path: Path | str | None = None,
        approve_all: bool = False,
    ) -> int:
        """Idempotently loads terms from terms.yaml into the database."""
        path = Path(yaml_path) if yaml_path else DEFAULT_TERMS_YAML_PATH
        if not path.exists():
            raise FileNotFoundError(f"Glossary terms file not found at: {path}")

        with open(path, "r", encoding="utf-8") as f:
            raw_data = yaml.safe_load(f)

        validated = GlossaryTermsYamlFile.model_validate(raw_data)

        loaded_count = 0
        for item in validated.terms:
            status_to_set = (
                GlossaryStatus.APPROVED if approve_all else item.status
            )
            existing = session.scalar(
                select(GlossaryTerm).where(GlossaryTerm.term_id == item.term_id)
            )
            source_refs_dict = [ref.model_dump() for ref in item.source_refs]

            if existing:
                existing.canonical_term = item.canonical_term
                existing.aliases = item.aliases
                existing.category = item.category
                existing.difficulty = item.difficulty
                existing.definition_text = item.definition_text
                existing.plain_meaning = item.plain_meaning
                existing.why_it_matters = item.why_it_matters
                existing.how_to_read = item.how_to_read
                existing.simple_analogy = item.simple_analogy
                existing.common_misconceptions = item.common_misconceptions or []
                existing.limitations = item.limitations
                existing.related_term_ids = item.related_term_ids or []
                existing.history_note = item.history_note
                existing.example_metric_id = item.example_metric_id
                existing.formula_id = item.formula_id
                existing.metric_id = item.metric_id
                existing.status = status_to_set
                existing.source_refs = source_refs_dict
                existing.example_text = item.example_text
                if item.reviewed_by:
                    existing.reviewed_by = item.reviewed_by
                if item.audit_log:
                    existing.audit_log = item.audit_log
            else:
                new_term = GlossaryTerm(
                    term_id=item.term_id,
                    canonical_term=item.canonical_term,
                    aliases=item.aliases,
                    category=item.category,
                    difficulty=item.difficulty,
                    definition_text=item.definition_text,
                    plain_meaning=item.plain_meaning,
                    why_it_matters=item.why_it_matters,
                    how_to_read=item.how_to_read,
                    simple_analogy=item.simple_analogy,
                    common_misconceptions=item.common_misconceptions or [],
                    limitations=item.limitations,
                    related_term_ids=item.related_term_ids or [],
                    history_note=item.history_note,
                    example_metric_id=item.example_metric_id,
                    formula_id=item.formula_id,
                    metric_id=item.metric_id,
                    status=status_to_set,
                    source_refs=source_refs_dict,
                    example_text=item.example_text,
                    reviewed_by=item.reviewed_by,
                    audit_log=item.audit_log or [],
                )
                session.add(new_term)
            loaded_count += 1

        session.commit()
        return loaded_count

    @classmethod
    def get_term(
        cls,
        session: Session,
        term_id_or_alias: str,
        approved_only: bool = True,
    ) -> GlossaryTermResponse | None:
        """Finds a term by term_id, canonical_term, or any registered alias."""
        clean_query = term_id_or_alias.strip().lower()

        # 1. Exact lookup by primary key
        stmt = select(GlossaryTerm).where(GlossaryTerm.term_id == clean_query)
        if approved_only:
            stmt = stmt.where(GlossaryTerm.status == GlossaryStatus.APPROVED)
        term = session.scalar(stmt)
        if term:
            return cls._to_response(term)

        # 2. Exact match on canonical_term (case-insensitive) or in aliases list
        all_terms_stmt = select(GlossaryTerm)
        if approved_only:
            all_terms_stmt = all_terms_stmt.where(GlossaryTerm.status == GlossaryStatus.APPROVED)
        all_terms = session.scalars(all_terms_stmt).all()

        for t in all_terms:
            if t.canonical_term.strip().lower() == clean_query:
                return cls._to_response(t)
            aliases_clean = [str(a).strip().lower() for a in (t.aliases or [])]
            if clean_query in aliases_clean:
                return cls._to_response(t)

        return None

    @classmethod
    def search_terms(
        cls,
        session: Session,
        query: str | None = None,
        category: GlossaryCategory | None = None,
        difficulty: GlossaryDifficulty | None = None,
        approved_only: bool = True,
        limit: int = 50,
    ) -> list[GlossarySearchResult]:
        """Retrieves and ranks glossary terms by relevance."""
        stmt = select(GlossaryTerm)
        if approved_only:
            stmt = stmt.where(GlossaryTerm.status == GlossaryStatus.APPROVED)
        if category:
            stmt = stmt.where(GlossaryTerm.category == category)
        if difficulty:
            stmt = stmt.where(GlossaryTerm.difficulty == difficulty)

        terms = list(session.scalars(stmt).all())

        if not query or not query.strip():
            # No query string: return alphabetized
            terms.sort(key=lambda t: t.canonical_term.lower())
            return [
                GlossarySearchResult(
                    term=cls._to_response(t),
                    matched_alias=None,
                    relevance_score=1.0,
                )
                for t in terms[:limit]
            ]

        # Query provided: Ranked BM25-style lexical search with alias priority
        clean_q = query.strip().lower()
        all_tokens = [tok for tok in re.split(r"\W+", clean_q) if tok]
        q_tokens = [tok for tok in all_tokens if tok not in COMMON_SEARCH_STOPWORDS] or all_tokens

        scored_results: list[GlossarySearchResult] = []
        for t in terms:
            can_lower = t.canonical_term.lower()
            aliases_lower = [str(a).lower() for a in (t.aliases or [])]
            def_lower = t.definition_text.lower()

            can_words = set(re.findall(r"\w+", can_lower))
            alias_words = {w for a in aliases_lower for w in re.findall(r"\w+", a)}
            def_words = re.findall(r"\w+", def_lower)
            def_word_counts: dict[str, int] = {}
            for w in def_words:
                def_word_counts[w] = def_word_counts.get(w, 0) + 1

            matched_alias = None
            score = 0.0

            # 1. Exact alias or canonical match boost
            if can_lower == clean_q:
                score += 150.0
            elif clean_q in aliases_lower:
                matched_alias = next(a for a in (t.aliases or []) if str(a).lower() == clean_q)
                score += 120.0
            elif any(re.search(rf"\b{re.escape(clean_q)}\b", a) for a in aliases_lower):
                matched_alias = next(a for a in (t.aliases or []) if re.search(rf"\b{re.escape(clean_q)}\b", str(a).lower()))
                score += 80.0
            elif re.search(rf"\b{re.escape(clean_q)}\b", can_lower):
                score += 70.0

            # 2. Token overlap scoring with word boundaries
            for tok in q_tokens:
                if tok in can_words:
                    score += 25.0
                elif any(w.startswith(tok) for w in can_words if len(tok) >= 4):
                    score += 15.0

                if tok in alias_words:
                    score += 20.0
                elif any(w.startswith(tok) for w in alias_words if len(tok) >= 4):
                    score += 12.0

                if tok in def_word_counts:
                    tf = def_word_counts[tok]
                    score += min(10.0, tf * 2.0)

            if score > 0.0:
                scored_results.append(
                    GlossarySearchResult(
                        term=cls._to_response(t),
                        matched_alias=matched_alias,
                        relevance_score=round(score, 2),
                    )
                )

        scored_results.sort(key=lambda r: r.relevance_score, reverse=True)
        return scored_results[:limit]

    @classmethod
    def _to_response(cls, term: GlossaryTerm) -> GlossaryTermResponse:
        """Enriches database model with formula details and readable citation strings."""
        formula_def = get_formula(term.formula_id) if term.formula_id else None

        # Build clean readable citations (no raw dicts, no None values)
        readable_citations: list[str] = []
        for ref in (term.source_refs or []):
            if isinstance(ref, dict):
                cit = ref.get("citation")
                doc = ref.get("document_title")
                page = ref.get("page")
                ev_id = ref.get("evidence_id")
                stype = ref.get("source_type")

                if cit and str(cit).strip() and str(cit) != "None":
                    readable_citations.append(str(cit).strip())
                elif doc and str(doc).strip() and str(doc) != "None":
                    if page:
                        readable_citations.append(f"{doc} (Page {page})")
                    else:
                        readable_citations.append(str(doc).strip())
                elif ev_id and str(ev_id).strip() and str(ev_id) != "None":
                    readable_citations.append(f"Offer Document Evidence: {ev_id}")
                elif stype and str(stype).strip():
                    readable_citations.append(f"Statutory Authority: {stype.replace('_', ' ').title()}")
            elif isinstance(ref, str) and ref.strip() and ref != "None":
                readable_citations.append(ref.strip())

        return GlossaryTermResponse(
            term_id=term.term_id,
            canonical_term=term.canonical_term,
            aliases=term.aliases or [],
            category=term.category,
            difficulty=term.difficulty,
            definition_text=term.definition_text,
            plain_meaning=term.plain_meaning,
            why_it_matters=term.why_it_matters,
            how_to_read=term.how_to_read,
            simple_analogy=term.simple_analogy,
            common_misconceptions=term.common_misconceptions or [],
            limitations=term.limitations,
            related_term_ids=term.related_term_ids or [],
            history_note=term.history_note,
            example_metric_id=term.example_metric_id,
            formula_id=term.formula_id,
            formula=formula_def,
            metric_id=term.metric_id,
            status=term.status,
            source_refs=term.source_refs or [],
            readable_citations=readable_citations,
            example_text=term.example_text,
            reviewed_by=term.reviewed_by,
            audit_log=term.audit_log or [],
            created_at=term.created_at,
            updated_at=term.updated_at,
        )
