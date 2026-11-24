import asyncio
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.extraction import ExtractionRun, ExtractionRunStatus
from app.models.indexing import Chunk
from app.repositories.extraction_repository import ExtractionRepository
from app.schemas.extraction import DryRunResponse, ExtractRequest, RawCandidateFact
from app.services.m1_extraction.chunk_selector import ChunkPrioritizer
from app.services.m1_extraction.gemini_service import (
    GeminiExtractionService,
    compute_cache_key,
    compute_chunk_hash,
)
from app.services.m1_extraction.guard_service import PostLLMGuard


class ExtractionService:
    """Orchestrates candidate extraction pipeline with caching, dry-run,
    and deterministic guards.
    """

    def __init__(
        self,
        session: AsyncSession,
        llm_service: GeminiExtractionService | None = None,
    ) -> None:
        self.session = session
        self.repo = ExtractionRepository(session)
        self.llm_service = llm_service or GeminiExtractionService()
        self.prioritizer = ChunkPrioritizer()

    async def get_version_chunks(self, version_id: str | uuid.UUID) -> list[Chunk]:
        """Fetch all chunks for a filing version in document order."""
        version_id_str = str(version_id)
        result = await self.session.execute(
            select(Chunk)
            .where(Chunk.version_id == version_id_str)
            .order_by(Chunk.page_start.asc(), Chunk.created_at.asc())
        )
        return list(result.scalars().all())

    async def dry_run_extraction(
        self,
        version_id: str | uuid.UUID,
        request: ExtractRequest,
    ) -> DryRunResponse:
        """Analyze chunks that would be extracted without invoking LLMs or saving data."""
        version_id_str = str(version_id)
        all_chunks = await self.get_version_chunks(version_id_str)
        selected_chunks = self.prioritizer.prioritize_chunks(
            all_chunks,
            section_filter=request.section_filter,
            max_chunks=request.max_chunks,
        )

        # Estimate tokens (~1.33 tokens per word + 150 prompt instruction tokens per chunk)
        total_tokens = sum(int(len(c.text.split()) * 1.33) + 150 for c in selected_chunks)
        # Pricing: Gemini 1.5 Flash ~$0.075 per 1,000,000 input tokens
        estimated_usd = round((total_tokens / 1_000_000) * 0.075, 6)

        samples = [
            {
                "chunk_id": str(c.chunk_id),
                "section_path": c.section_path,
                "page_start": c.page_start,
                "page_end": c.page_end,
                "token_count": c.token_count,
                "snippet": c.text[:200] + "..." if len(c.text) > 200 else c.text,
            }
            for c in selected_chunks[:5]
        ]

        return DryRunResponse(
            dry_run=True,
            version_id=version_id_str,
            total_chunks=len(all_chunks),
            selected_chunks_count=len(selected_chunks),
            estimated_input_tokens=total_tokens,
            estimated_cost_usd=estimated_usd,
            selected_sections=list({c.section_path for c in selected_chunks if c.section_path}),
            sample_chunks=samples,
        )

    async def run_extraction(
        self,
        version_id: str | uuid.UUID,
        request: ExtractRequest,
    ) -> ExtractionRun:
        """Execute extraction run over filing chunks with deterministic caching and guards."""
        version_id_str = str(version_id)
        all_chunks = await self.get_version_chunks(version_id_str)
        selected_chunks = self.prioritizer.prioritize_chunks(
            all_chunks,
            section_filter=request.section_filter,
            max_chunks=request.max_chunks,
        )

        config_dict = request.model_dump()
        run = await self.repo.create_run(
            version_id=version_id_str,
            model_id=request.model_id,
            prompt_version=request.prompt_version,
            config_json=config_dict,
        )

        supplied_chunk_ids = {str(c.chunk_id) for c in selected_chunks}
        semaphore = asyncio.Semaphore(request.concurrency_limit)

        async def fetch_llm_chunk(chunk: Chunk) -> tuple[Chunk, list[RawCandidateFact], int]:
            async with semaphore:
                raw_candidates, tokens, _ = await self.llm_service.extract_chunk(
                    chunk_id=str(chunk.chunk_id),
                    chunk_text=chunk.text,
                    section_path=chunk.section_path,
                    page_start=chunk.page_start,
                    page_end=chunk.page_end,
                )
                return chunk, raw_candidates, tokens

        try:
            batch_size = request.batch_size
            for i in range(0, len(selected_chunks), batch_size):
                chunk_batch = selected_chunks[i : i + batch_size]

                # 1. Check cache for all chunks in current batch
                cache_keys = {
                    c.chunk_id: compute_cache_key(
                        compute_chunk_hash(c.text),
                        request.prompt_version,
                        request.model_id,
                    )
                    for c in chunk_batch
                }

                chunks_to_call: list[Chunk] = []
                batch_results: list[tuple[Chunk, list[RawCandidateFact], int, bool]] = []

                for c in chunk_batch:
                    ck = cache_keys[c.chunk_id]
                    cached = await self.repo.get_llm_cache(ck)
                    if cached:
                        raw_cands = [
                            RawCandidateFact.model_validate(rc)
                            for rc in cached.response_json.get("candidates", [])
                        ]
                        batch_results.append((c, raw_cands, 0, True))
                    else:
                        chunks_to_call.append(c)

                # 2. Concurrently call LLM for cache misses
                if chunks_to_call:
                    llm_outs = await asyncio.gather(*(fetch_llm_chunk(c) for c in chunks_to_call))
                    for c, raw_cands, tokens in llm_outs:
                        batch_results.append((c, raw_cands, tokens, False))

                # 3. Guard validation and persistence
                for c, raw_candidates, tokens_cost, was_cached in batch_results:
                    chunk_id_str = str(c.chunk_id)
                    chunk_hash = compute_chunk_hash(c.text)
                    cache_key = cache_keys[c.chunk_id]

                    # Save to cache if newly fetched
                    if not was_cached:
                        await self.repo.save_llm_cache(
                            cache_key=cache_key,
                            chunk_hash=chunk_hash,
                            prompt_version=request.prompt_version,
                            model_id=request.model_id,
                            response_json={
                                "candidates": [rc.model_dump() for rc in raw_candidates]
                            },
                            token_count=tokens_cost,
                        )

                    valid_candidates: list[dict[str, Any]] = []
                    rejected_items: list[dict[str, Any]] = []

                    for raw_cand in raw_candidates:
                        guard_result = PostLLMGuard.validate_candidate(
                            raw_candidate=raw_cand,
                            expected_chunk_id=chunk_id_str,
                            chunk_text=c.text,
                            chunk_page=c.page_start,
                            run_id=str(run.run_id),
                            supplied_chunk_ids=supplied_chunk_ids,
                        )
                        if guard_result.is_valid and guard_result.candidate_data:
                            valid_candidates.append(guard_result.candidate_data)
                        elif guard_result.rejected_data:
                            rejected_items.append(guard_result.rejected_data)

                    await self.repo.persist_extraction_batch(
                        run_id=run.run_id,
                        candidates_data=valid_candidates,
                        rejected_data=rejected_items,
                        tokens_added=tokens_cost,
                    )

                await self.session.commit()

            await self.repo.complete_run(run.run_id, ExtractionRunStatus.COMPLETED)
            await self.session.commit()

        except Exception:
            await self.session.rollback()
            await self.repo.complete_run(run.run_id, ExtractionRunStatus.FAILED)
            await self.session.commit()
            raise

        completed_run = await self.repo.get_run_by_id(run.run_id, include_details=True)
        return completed_run or run
