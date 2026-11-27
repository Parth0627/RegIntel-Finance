"""RegIntel Finance - Module 3 Curated Glossary Endpoints (M3.1).

Public and educational REST endpoints for financial and regulatory terms.
Adheres strictly to M3 Contract:
- Resolves terms by primary ID or registered aliases
- Only APPROVED terms are served to learners by default
- Ranked candidate retrieval over glossary definitions
"""

from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.envelope import ResponseEnvelope, ok_response
from app.db.session import get_sync_db
from app.models.glossary import (
    GlossaryCategory,
    GlossaryDifficulty,
    GlossaryStatus,
)
from app.schemas.glossary import GlossarySearchResult, GlossaryTermResponse
from app.services.m3_learning.glossary_service import GlossaryService
from app.api.deps_auth import public

# Read-only, open to everyone
router = APIRouter(prefix="/glossary", tags=["glossary"], dependencies=[Depends(public)])


@router.get("", response_model=ResponseEnvelope[list[GlossarySearchResult]])
def search_glossary(
    query: Annotated[str | None, Query(description="Search term, alias, or keyword")] = None,
    category: Annotated[GlossaryCategory | None, Query(description="Filter by category")] = None,
    difficulty: Annotated[GlossaryDifficulty | None, Query(description="Filter by difficulty")] = None,
    include_draft: Annotated[bool, Query(description="Include unapproved draft terms (admin only)")] = False,
    limit: Annotated[int, Query(ge=1, le=100, description="Max results")] = 50,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[list[GlossarySearchResult]]:
    """Retrieves ranked glossary terms. Only APPROVED terms are served to learners by default."""
    results = GlossaryService.search_terms(
        session=db,
        query=query,
        category=category,
        difficulty=difficulty,
        approved_only=not include_draft,
        limit=limit,
    )
    return ok_response(data=results)


@router.get("/{term_id}", response_model=ResponseEnvelope[GlossaryTermResponse])
def get_glossary_term(
    term_id: str,
    include_draft: Annotated[bool, Query(description="Include unapproved draft terms")] = False,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[GlossaryTermResponse]:
    """Retrieves a specific glossary term by term_id or alias."""
    term = GlossaryService.get_term(
        session=db,
        term_id_or_alias=term_id,
        approved_only=not include_draft,
    )
    if not term:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Glossary term '{term_id}' not found or not yet approved for learners",
        )
    return ok_response(data=term)
