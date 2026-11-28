import logging
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.envelope import ResponseEnvelope, ok_response
from app.db.session import get_db_session
from app.repositories.indexing_repository import IndexingRepository
from app.schemas.indexing import ChunkSearchHit, SearchDebugResponse
from app.services.m1_ingestion.embedding_service import BGESmallEmbeddingService
from app.api.deps_auth import require_admin

logger = logging.getLogger("regintel.api.debug")
router = APIRouter(prefix="/debug", tags=["Debug (Non-Public / Internal Dev Only)"])


@router.get(
    "/search",
    response_model=ResponseEnvelope[SearchDebugResponse],
    summary="Internal debug search (Dev Only)",
    description=(
        "Internal debug endpoint for inspecting lexical, dense, and hybrid RRF "
        "retrieval results with provenance."
    ), dependencies=[Depends(require_admin)],
)
async def debug_search(
    q: str = Query(..., min_length=1, description="Search query string"),
    company_id: str | None = Query(
        None, description="Optional company ID filter for tenant isolation"
    ),
    mode: Literal["lexical", "dense", "hybrid"] = Query(
        "hybrid", description="Search mode: lexical | dense | hybrid"
    ),
    limit: int = Query(10, ge=1, le=50, description="Max chunks to retrieve"),
    session: AsyncSession = Depends(get_db_session),
) -> ResponseEnvelope[SearchDebugResponse]:
    """Inspects chunk retrieval ranking and fusion scores."""
    filters = {}
    if company_id:
        filters["company_id"] = company_id

    repo = IndexingRepository(session)
    embedder = BGESmallEmbeddingService()

    if mode == "lexical":
        scored_chunks = await repo.search_lexical(query=q, filters=filters, limit=limit)
    elif mode == "dense":
        query_vec = embedder.embed_query(q)
        scored_chunks = await repo.search_dense(
            query_vector=query_vec, filters=filters, limit=limit
        )
    else:  # hybrid
        query_vec = embedder.embed_query(q)
        scored_chunks = await repo.search_hybrid(
            query=q,
            query_vector=query_vec,
            filters=filters,
            limit=limit,
        )

    hits = [
        ChunkSearchHit(
            chunk_id=c.chunk_id,
            chunk_type=c.chunk_type,
            page_start=c.page_start,
            page_end=c.page_end,
            section_path=c.section_path,
            text=c.text,
            score=score,
            token_count=c.token_count,
            source_block_ids=c.source_block_ids or [],
            source_table_id=c.source_table_id,
            company_id=c.company_id,
            version_id=c.version_id,
        )
        for c, score in scored_chunks
    ]

    response_data = SearchDebugResponse(
        query=q,
        mode=mode,
        total_hits=len(hits),
        hits=hits,
    )
    return ok_response(data=response_data)
