import math
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.filings import Document, DocumentVersion
from app.models.indexing import Chunk


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    """Computes cosine similarity between two float vectors."""
    dot = sum(a * b for a, b in zip(v1, v2, strict=False))
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(a * a for a in v2))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot / (norm1 * norm2)


def rrf_fuse(
    rankings: list[list[tuple[Chunk, float]]],
    k: int = 60,
    limit: int = 20,
) -> list[tuple[Chunk, float]]:
    """Combines multiple ranked lists using Reciprocal Rank Fusion:
    RRF(d) = sum(1 / (k + rank_i(d))).

    Args:
        rankings: List of ranked result lists [(Chunk, score), ...].
        k: Smoothing constant (default 60).
        limit: Max number of fused results to return.

    Returns:
        List of (Chunk, rrf_score) ordered by fused score descending.
    """
    scores_by_id: dict[str, float] = {}
    chunks_by_id: dict[str, Chunk] = {}

    for ranking in rankings:
        for rank_idx, (chunk, _) in enumerate(ranking):
            # 1-based rank
            rank = rank_idx + 1
            reciprocal_score = 1.0 / (k + rank)
            c_id = chunk.chunk_id
            scores_by_id[c_id] = scores_by_id.get(c_id, 0.0) + reciprocal_score
            chunks_by_id[c_id] = chunk

    # Sort descending by fused score
    sorted_items = sorted(scores_by_id.items(), key=lambda x: x[1], reverse=True)
    return [(chunks_by_id[cid], round(score, 6)) for cid, score in sorted_items[:limit]]


class IndexingRepository:
    """Repository handling Chunk persistence, exact dense vector search, and RRF fusion."""

    def __init__(self, session: AsyncSession) -> None:

        self.session = session

    async def save_chunks(self, version_id: str, chunks: list[Chunk]) -> None:
        """Transactionally replaces all chunks for a document version."""
        await self.session.execute(delete(Chunk).where(Chunk.version_id == version_id))
        await self.session.flush()

        self.session.add_all(chunks)
        await self.session.commit()

    def _apply_filters(self, stmt: Any, filters: dict[str, Any] | None) -> Any:
        """Applies company, section, version, and document type filters."""
        if not filters:
            return stmt

        # Company filter (strict isolation)
        company_id = filters.get("company_id")
        if company_id:
            if isinstance(company_id, list):
                stmt = stmt.where(Chunk.company_id.in_(company_id))
            else:
                stmt = stmt.where(Chunk.company_id == company_id)

        # Version filter
        version_id = filters.get("version_id")
        if version_id:
            stmt = stmt.where(Chunk.version_id == version_id)

        # Section filter
        section = filters.get("section")
        if section:
            stmt = stmt.where(Chunk.section_path.ilike(f"%{section}%"))

        return stmt

    async def search_lexical(
        self,
        query: str,
        filters: dict[str, Any] | None = None,
        limit: int = 20,
    ) -> list[tuple[Chunk, float]]:
        """Performs lexical BM25/FTS search on chunk text with metadata filtering."""
        stmt = select(Chunk).options(
            selectinload(Chunk.document_version)
            .selectinload(DocumentVersion.document)
            .selectinload(Document.company)
        )
        stmt = self._apply_filters(stmt, filters)

        result = await self.session.execute(stmt)
        all_chunks = result.scalars().all()

        query_terms = [t.lower() for t in query.split() if len(t) > 1]
        if not query_terms:
            return []

        scored_chunks: list[tuple[Chunk, float]] = []
        for c in all_chunks:
            text_lower = c.text.lower()
            # Exact phrase match bonus
            phrase_bonus = 2.0 if query.lower() in text_lower else 0.0

            # Term frequency score
            matches = sum(text_lower.count(term) for term in query_terms)
            if matches > 0 or phrase_bonus > 0:
                score = matches + phrase_bonus
                scored_chunks.append((c, float(score)))

        scored_chunks.sort(key=lambda x: x[1], reverse=True)
        return scored_chunks[:limit]

    async def search_dense(
        self,
        query_vector: list[float],
        filters: dict[str, Any] | None = None,
        limit: int = 20,
    ) -> list[tuple[Chunk, float]]:
        """Performs exact dense cosine vector search with metadata filtering."""
        stmt = select(Chunk).options(
            selectinload(Chunk.document_version)
            .selectinload(DocumentVersion.document)
            .selectinload(Document.company)
        )
        stmt = self._apply_filters(stmt, filters)

        result = await self.session.execute(stmt)
        all_chunks = result.scalars().all()

        scored_chunks: list[tuple[Chunk, float]] = []
        for c in all_chunks:
            if c.embedding:
                sim = cosine_similarity(query_vector, c.embedding)
                scored_chunks.append((c, round(sim, 6)))

        scored_chunks.sort(key=lambda x: x[1], reverse=True)
        return scored_chunks[:limit]

    async def search_hybrid(
        self,
        query: str,
        query_vector: list[float],
        filters: dict[str, Any] | None = None,
        limit: int = 10,
        k: int = 60,
    ) -> list[tuple[Chunk, float]]:
        """Performs hybrid retrieval by running lexical and dense searches and fusing via RRF."""
        lexical_results = await self.search_lexical(query, filters=filters, limit=30)
        dense_results = await self.search_dense(query_vector, filters=filters, limit=30)
        return rrf_fuse([lexical_results, dense_results], k=k, limit=limit)
