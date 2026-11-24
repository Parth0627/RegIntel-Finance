import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.db.session import async_session_factory
from app.models.filings import DocumentVersionStatus
from app.models.parsing import Block, Page, Table
from app.repositories.filings_repository import FilingsRepository
from app.repositories.indexing_repository import IndexingRepository
from app.repositories.parsing_repository import ParsingRepository
from app.services.m1_ingestion.chunking_service import ChunkingService
from app.services.m1_ingestion.embedding_service import (
    BGESmallEmbeddingService,
    get_index_version,
)
from app.services.m1_ingestion.parsing_service import ParsingService
from app.services.m1_ingestion.storage import get_storage_service
from app.workers.celery_app import celery_app

logger = logging.getLogger("regintel.worker")
settings = get_settings()


@celery_app.task(name="tasks.ping")
def ping_task() -> dict[str, Any]:
    """Trivial Celery ping task to verify task dispatching and result backend round-trip."""
    logger.info("Executing Celery ping_task")
    return {
        "pong": True,
        "timestamp": datetime.now(UTC).isoformat(),
        "status": "healthy",
    }


async def _parse_document_async(version_id: str) -> dict[str, Any]:
    """Asynchronous orchestration for parsing a document version."""
    storage = get_storage_service()

    # 1. Fetch document version record and set status to PARSING
    async with async_session_factory() as session:
        filings_repo = FilingsRepository(session)
        version = await filings_repo.get_version(version_id)
        if not version:
            raise ValueError(f"DocumentVersion {version_id} not found in database")

        version.status = DocumentVersionStatus.PARSING
        await session.commit()
        storage_ref = version.storage_ref

    # 2. Resolve storage path and parse document
    try:
        file_path = storage.get_file_path(storage_ref)
        if not file_path.exists():
            raise FileNotFoundError(
                f"Storage file {file_path} for version {version_id} does not exist"
            )

        parsing_service = ParsingService()
        pages, blocks, tables, cells = parsing_service.parse_document(file_path, version_id)

        # 3. Save parsed results transactionally (idempotent replace)
        async with async_session_factory() as session:
            parsing_repo = ParsingRepository(session)
            await parsing_repo.save_parsed_document(
                version_id=version_id,
                pages=pages,
                blocks=blocks,
                tables=tables,
                cells=cells,
            )

        logger.info(
            f"Successfully parsed and saved version {version_id}: {len(pages)} pages, "
            f"{len(blocks)} blocks, {len(tables)} tables, {len(cells)} cells."
        )

        return {
            "version_id": version_id,
            "status": "PARSED",
            "page_count": len(pages),
            "block_count": len(blocks),
            "table_count": len(tables),
            "cell_count": len(cells),
        }
    except Exception as exc:
        logger.error(
            f"Error during document parsing for version {version_id}: {exc}",
            exc_info=True,
        )
        async with async_session_factory() as session:
            parsing_repo = ParsingRepository(session)
            await parsing_repo.mark_version_failed(version_id, error_message=str(exc))
        raise


@celery_app.task(
    bind=True,
    name="tasks.parse_document",
    max_retries=3,
    default_retry_delay=5,
)
def parse_document(self: Any, version_id: str) -> dict[str, Any]:
    """Celery task to parse an ingested document version into pages, blocks, and tables.

    Idempotent: deletes prior derived rows transactionally, preserves original PDF bytes,
    and updates document_version.status.
    """
    logger.info(
        f"Worker received parse_document for version {version_id} [Task ID: {self.request.id}]"
    )
    try:
        return asyncio.run(_parse_document_async(version_id))
    except Exception as exc:
        logger.error(f"parse_document task failed for version {version_id}: {exc}")
        if self.request.retries < self.max_retries and isinstance(
            exc, (ConnectionError, TimeoutError)
        ):
            raise self.retry(exc=exc, countdown=5 * (2**self.request.retries)) from exc
        raise


async def _build_index_async(version_id: str) -> dict[str, Any]:
    """Asynchronous orchestration for building vector & full-text chunks."""
    async with async_session_factory() as session:
        filings_repo = FilingsRepository(session)
        version = await filings_repo.get_version(version_id)
        if not version:
            raise ValueError(f"DocumentVersion {version_id} not found in database")
        company_id = version.document.company_id

        # 1. Fetch parsed pages, blocks, tables
        stmt_pages = select(Page).where(Page.version_id == version_id).order_by(Page.page_number)
        pages = list((await session.execute(stmt_pages)).scalars().all())

        stmt_blocks = (
            select(Block)
            .join(Page)
            .where(Page.version_id == version_id)
            .order_by(Page.page_number, Block.reading_order)
        )
        blocks = list((await session.execute(stmt_blocks)).scalars().all())

        stmt_tables = (
            select(Table)
            .options(selectinload(Table.cells))
            .where(Table.version_id == version_id)
            .order_by(Table.table_id)
        )
        tables = list((await session.execute(stmt_tables)).scalars().all())

        # 2. Structure-aware chunking
        index_version = get_index_version()
        chunker = ChunkingService()
        chunks = chunker.create_chunks(
            version_id=version_id,
            company_id=company_id,
            pages=pages,
            blocks=blocks,
            tables=tables,
            index_version=index_version,
        )

        # 3. Dense embeddings
        embed_service = BGESmallEmbeddingService()
        texts = [c.text for c in chunks]
        embeddings = embed_service.embed_texts(texts)
        for c, emb in zip(chunks, embeddings, strict=True):
            c.embedding = emb

        # 4. Transactionally replace chunks (idempotent rebuild)
        idx_repo = IndexingRepository(session)
        await idx_repo.save_chunks(version_id, chunks)

        logger.info(
            f"Successfully built index for version {version_id}: {len(chunks)} chunks created."
        )

        return {
            "version_id": version_id,
            "status": "INDEXED",
            "chunk_count": len(chunks),
            "index_version": index_version,
        }


@celery_app.task(
    bind=True,
    name="tasks.build_index",
    max_retries=3,
    default_retry_delay=5,
)
def build_index(self: Any, version_id: str) -> dict[str, Any]:
    """Celery task to build structure-aware chunks and dense/lexical index.

    Idempotent: replaces existing chunks for that version inside a single transaction.
    """
    logger.info(
        f"Worker received build_index for version {version_id} [Task ID: {self.request.id}]"
    )
    try:
        return asyncio.run(_build_index_async(version_id))
    except Exception as exc:
        logger.error(f"build_index task failed for version {version_id}: {exc}")
        if self.request.retries < self.max_retries and isinstance(
            exc, (ConnectionError, TimeoutError)
        ):
            raise self.retry(exc=exc, countdown=5 * (2**self.request.retries)) from exc
        raise


async def _extract_candidates_async(
    version_id: str,
    run_config: dict[str, Any],
) -> dict[str, Any]:
    """Asynchronous runner for candidate extraction pipeline."""
    import uuid

    from app.schemas.extraction import ExtractRequest
    from app.services.m1_extraction.extraction_service import ExtractionService

    req = ExtractRequest.model_validate(run_config)
    async with async_session_factory() as session:
        service = ExtractionService(session)
        run = await service.run_extraction(uuid.UUID(version_id), req)
        return {
            "run_id": str(run.run_id),
            "version_id": str(run.version_id),
            "status": run.status.value,
            "candidates_count": run.candidates_count,
            "rejected_count": run.rejected_count,
            "cost_tokens": run.cost_tokens,
            "chunks_processed": run.chunks_processed,
        }


@celery_app.task(
    bind=True,
    name="tasks.extract_candidates",
    max_retries=3,
    default_retry_delay=5,
)
def extract_candidates(self: Any, version_id: str, run_config: dict[str, Any]) -> dict[str, Any]:
    """Celery task to extract proposed candidate facts and relations from filing chunks."""
    logger.info(
        f"Worker received extract_candidates for version {version_id} [Task ID: {self.request.id}]"
    )
    try:
        return asyncio.run(_extract_candidates_async(version_id, run_config))
    except Exception as exc:
        logger.error(f"extract_candidates task failed for version {version_id}: {exc}")
        if self.request.retries < self.max_retries and isinstance(
            exc, (ConnectionError, TimeoutError)
        ):
            raise self.retry(exc=exc, countdown=5 * (2**self.request.retries)) from exc
        raise
