import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.extraction import (
    CandidateFact,
    ExtractionRun,
    ExtractionRunStatus,
    LLMCache,
    RejectedCandidate,
)


class ExtractionRepository:
    """Persistence manager for extraction runs, proposed candidates, and cache."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_run(
        self,
        version_id: str | uuid.UUID,
        model_id: str,
        prompt_version: str,
        config_json: dict[str, Any],
        schema_version: str = "v1",
    ) -> ExtractionRun:
        """Create a new extraction run in RUNNING status."""
        run = ExtractionRun(
            run_id=str(uuid.uuid4()),
            version_id=str(version_id),
            model_id=model_id,
            prompt_version=prompt_version,
            schema_version=schema_version,
            status=ExtractionRunStatus.RUNNING,
            started_at=datetime.now(UTC),
            config_json=config_json,
            cost_tokens=0,
            chunks_processed=0,
            candidates_count=0,
            rejected_count=0,
        )
        self.session.add(run)
        await self.session.flush()
        return run

    async def get_run_by_id(
        self,
        run_id: str | uuid.UUID,
        include_details: bool = True,
    ) -> ExtractionRun | None:
        """Fetch an extraction run by ID, optionally loading all candidates and rejected items."""
        run_id_str = str(run_id)
        query = select(ExtractionRun).where(ExtractionRun.run_id == run_id_str)
        if include_details:
            query = query.options(
                selectinload(ExtractionRun.candidates),
                selectinload(ExtractionRun.rejected_candidates),
            )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_llm_cache(self, cache_key: str) -> LLMCache | None:
        """Fetch cached LLM response by cache_key."""
        result = await self.session.execute(select(LLMCache).where(LLMCache.cache_key == cache_key))
        return result.scalar_one_or_none()

    async def save_llm_cache(
        self,
        cache_key: str,
        chunk_hash: str,
        prompt_version: str,
        model_id: str,
        response_json: dict[str, Any],
        token_count: int,
    ) -> LLMCache:
        """Store LLM response into cache table."""
        existing = await self.get_llm_cache(cache_key)
        if existing:
            return existing

        cache_entry = LLMCache(
            cache_key=cache_key,
            chunk_hash=chunk_hash,
            prompt_version=prompt_version,
            model_id=model_id,
            response_json=response_json,
            token_count=token_count,
            created_at=datetime.now(UTC),
        )
        self.session.add(cache_entry)
        await self.session.flush()
        return cache_entry

    async def persist_extraction_batch(
        self,
        run_id: str | uuid.UUID,
        candidates_data: list[dict[str, Any]],
        rejected_data: list[dict[str, Any]],
        tokens_added: int,
    ) -> None:
        """Persist candidates and rejected records transactionally."""
        run_id_str = str(run_id)
        # Add candidate facts
        for cdata in candidates_data:
            fact = CandidateFact(
                candidate_id=str(cdata.get("candidate_id", uuid.uuid4())),
                run_id=run_id_str,
                subject_mention=cdata["subject_mention"],
                subject_entity_id=str(cdata["subject_entity_id"])
                if cdata.get("subject_entity_id")
                else None,
                relation_type=cdata.get("relation_type"),
                object_mention=cdata["object_mention"],
                object_entity_id=str(cdata["object_entity_id"])
                if cdata.get("object_entity_id")
                else None,
                value_numeric=cdata.get("value_numeric"),
                unit=cdata.get("unit"),
                period=cdata.get("period"),
                basis=cdata.get("basis"),
                evidence_chunk_id=str(cdata["evidence_chunk_id"]),
                evidence_page=cdata["evidence_page"],
                evidence_quote=cdata["evidence_quote"],
                evidence_bbox=cdata.get("evidence_bbox"),
                confidence=cdata.get("confidence", 0.850),
                status=cdata["status"],
                raw_llm_json=cdata["raw_llm_json"],
                created_at=datetime.now(UTC),
            )
            self.session.add(fact)

        # Add rejected items
        for rdata in rejected_data:
            rej = RejectedCandidate(
                rejection_id=str(uuid.uuid4()),
                run_id=run_id_str,
                evidence_chunk_id=str(rdata["evidence_chunk_id"])
                if rdata.get("evidence_chunk_id")
                else None,
                reason=rdata["reason"],
                raw_candidate_json=rdata["raw_candidate_json"],
                created_at=datetime.now(UTC),
            )
            self.session.add(rej)

        # Update run counters
        run = await self.get_run_by_id(run_id_str, include_details=False)
        if run:
            run.chunks_processed += 1
            run.candidates_count += len(candidates_data)
            run.rejected_count += len(rejected_data)
            run.cost_tokens += tokens_added

        await self.session.flush()

    async def complete_run(
        self,
        run_id: str | uuid.UUID,
        status: ExtractionRunStatus = ExtractionRunStatus.COMPLETED,
    ) -> ExtractionRun | None:
        """Mark extraction run as completed or failed."""
        run = await self.get_run_by_id(run_id, include_details=False)
        if run:
            run.status = status
            run.finished_at = datetime.now(UTC)
            await self.session.flush()
        return run
