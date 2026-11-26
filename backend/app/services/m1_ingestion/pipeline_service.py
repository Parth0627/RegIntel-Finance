"""Unified Ingestion Pipeline Orchestrator for administrative and batch execution."""

import logging
import tempfile
import time
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import NotFoundError, ValidationError
from app.models.entities import Entity, EntityStatus, EntityType
from app.models.extraction import CandidateFact
from app.models.filings import Company, Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.indexing import Chunk
from app.models.parsing import Block, Page, Table
from app.models.review import ReviewItem
from app.models.validation import Fact, FactStatus
from app.repositories.filings_repository import FilingsRepository
from app.repositories.parsing_repository import ParsingRepository
from app.services.m1_extraction.entity_resolver import EntityResolutionService
from app.services.m1_extraction.extraction_service import ExtractionService
from app.services.m1_graph.graph_store import get_graph_store
from app.services.m1_graph.outbox_worker import OutboxWorker
from app.services.m1_ingestion.chunking_service import ChunkingService
from app.services.m1_ingestion.parsing_service import ParsingService
from app.services.m1_ingestion.registry_service import RegistryService
from app.services.m1_validation.validation_service import ValidationService

logger = logging.getLogger("regintel.pipeline_service")


class IngestionPipelineService:
    """Orchestrates end-to-end ingestion across all pipeline stages with per-stage idempotency."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def ingest_filing_bytes(
        self,
        content: bytes,
        company_id: str,
        filing_type: FilingType | str,
        title: str | None = None,
        version_label: str = "v1",
        supersedes_version_id: str | None = None,
        source_url: str | None = None,
        resume: bool = True,
    ) -> dict[str, Any]:
        """Runs the complete ingestion pipeline on filing bytes with resumable idempotency."""
        t_start = time.time()

        # 1. Resolve Company
        stmt_comp = select(Company).where(
            (Company.company_id == company_id) | (Company.canonical_name == company_id)
        )
        res_comp = await self.session.execute(stmt_comp)
        company = res_comp.scalar_one_or_none()
        if not company:
            raise NotFoundError(f"Company ID or name '{company_id}' not found", code="COMPANY_NOT_FOUND")

        ft_enum = FilingType(filing_type) if isinstance(filing_type, str) else filing_type
        doc_title = title or f"{company.canonical_name} {ft_enum.value}"
        src_url = source_url or f"urn:regintel:filing:{company.company_id}:{ft_enum.value.lower()}"

        stages: dict[str, dict[str, Any]] = {}

        # -------------------------------------------------------------
        # Stage 1: Register Filing Bytes
        # -------------------------------------------------------------
        reg_service = RegistryService(self.session)
        summary, is_duplicate = await reg_service.register_filing_bytes(
            content=content,
            company_name=company.canonical_name,
            cin=company.cin,
            isin=company.isin,
            sector=company.sector,
            filing_type=ft_enum,
            title=doc_title,
            source_url=src_url,
            supersedes_version_id=supersedes_version_id,
            version_label=version_label,
        )
        version_id = summary.version_id
        stages["register"] = {
            "status": "skipped" if (is_duplicate and resume) else "completed",
            "version_id": version_id,
            "sha256": summary.sha256,
            "byte_size": summary.byte_size,
        }

        # -------------------------------------------------------------
        # Stage 2: Parse Pages & Blocks
        # -------------------------------------------------------------
        page_count_stmt = select(func.count(Page.page_id)).where(Page.version_id == version_id)
        page_count_res = await self.session.execute(page_count_stmt)
        existing_pages_count = page_count_res.scalar() or 0

        if existing_pages_count > 0 and resume:
            stages["parse"] = {
                "status": "skipped",
                "page_count": existing_pages_count,
            }
        else:
            try:
                # The parser reads a file path, so the uploaded bytes go to a temporary file
                parsing_service = ParsingService()
                with tempfile.TemporaryDirectory() as tmp:
                    pdf_path = Path(tmp) / "upload.pdf"
                    pdf_path.write_bytes(content)
                    parsed_pages, blocks, tables, cells = parsing_service.parse_document(
                        pdf_path, version_id
                    )
                parsing_repo = ParsingRepository(self.session)
                await parsing_repo.save_parsed_document(
                    version_id, parsed_pages, blocks, tables, cells
                )

                # Update version status
                ver_stmt = select(DocumentVersion).where(DocumentVersion.version_id == version_id)
                ver_res = await self.session.execute(ver_stmt)
                doc_ver = ver_res.scalar_one_or_none()
                if doc_ver:
                    doc_ver.status = DocumentVersionStatus.PARSED
                    doc_ver.page_count = len(parsed_pages)
                await self.session.commit()

                stages["parse"] = {
                    "status": "completed",
                    "page_count": len(parsed_pages),
                }
            except Exception as exc:
                stages["parse"] = {"status": "failed", "error": str(exc)}
                return self._build_result(company, version_id, stages, t_start, error=str(exc))

        # -------------------------------------------------------------
        # Stage 3: Chunk and Index
        # -------------------------------------------------------------
        chunk_count_stmt = select(func.count(Chunk.chunk_id)).where(Chunk.version_id == version_id)
        chunk_count_res = await self.session.execute(chunk_count_stmt)
        existing_chunks_count = chunk_count_res.scalar() or 0

        if existing_chunks_count > 0 and resume:
            stages["chunk_index"] = {
                "status": "skipped",
                "chunk_count": existing_chunks_count,
            }
        else:
            try:
                pages_stmt = (
                    select(Page)
                    .options(selectinload(Page.blocks), selectinload(Page.tables).selectinload(Table.cells))
                    .where(Page.version_id == version_id)
                    .order_by(Page.page_number)
                )
                pages_res = await self.session.execute(pages_stmt)
                db_pages = list(pages_res.scalars().all())

                tables_stmt = (
                    select(Table)
                    .options(selectinload(Table.cells))
                    .join(Page, Table.page_id == Page.page_id)
                    .where(Page.version_id == version_id)
                )
                tables_res = await self.session.execute(tables_stmt)
                db_tables = list(tables_res.scalars().all())

                chunk_service = ChunkingService()
                chunks = chunk_service.create_chunks(db_pages, db_tables)
                for chk in chunks:
                    self.session.add(chk)
                await self.session.commit()

                stages["chunk_index"] = {
                    "status": "completed",
                    "chunk_count": len(chunks),
                }
            except Exception as exc:
                stages["chunk_index"] = {"status": "failed", "error": str(exc)}
                return self._build_result(company, version_id, stages, t_start, error=str(exc))

        # -------------------------------------------------------------
        # Stage 4: Candidate Extraction
        # -------------------------------------------------------------
        cand_count_stmt = select(func.count(CandidateFact.candidate_id)).where(
            CandidateFact.version_id == version_id
        )
        cand_count_res = await self.session.execute(cand_count_stmt)
        existing_cand_count = cand_count_res.scalar() or 0

        if existing_cand_count > 0 and resume:
            cand_stmt = select(CandidateFact).where(CandidateFact.version_id == version_id)
            cands = list((await self.session.execute(cand_stmt)).scalars().all())
            stages["extract"] = {
                "status": "skipped",
                "candidate_count": len(cands),
            }
        else:
            try:
                extraction_service = ExtractionService(self.session)
                cands = await extraction_service.run_extraction(version_id, use_llm=False)
                stages["extract"] = {
                    "status": "completed",
                    "candidate_count": len(cands),
                }
            except Exception as exc:
                stages["extract"] = {"status": "failed", "error": str(exc)}
                return self._build_result(company, version_id, stages, t_start, error=str(exc))

        # -------------------------------------------------------------
        # Stage 5: Entity Resolution
        # -------------------------------------------------------------
        try:
            resolver = EntityResolutionService(self.session)
            cand_stmt = select(CandidateFact).where(CandidateFact.version_id == version_id)
            cands_to_resolve = list((await self.session.execute(cand_stmt)).scalars().all())
            if cands_to_resolve:
                await resolver.resolve_candidate_facts(cands_to_resolve)
            stages["resolve"] = {
                "status": "completed",
                "resolved_count": len(cands_to_resolve),
            }
        except Exception as exc:
            stages["resolve"] = {"status": "failed", "error": str(exc)}
            return self._build_result(company, version_id, stages, t_start, error=str(exc))

        # -------------------------------------------------------------
        # Stage 6: Validation Engine
        # -------------------------------------------------------------
        fact_count_stmt = select(func.count(Fact.fact_id)).where(Fact.version_id == version_id)
        fact_count_res = await self.session.execute(fact_count_stmt)
        existing_facts_count = fact_count_res.scalar() or 0

        if existing_facts_count > 0 and resume:
            stages["validate"] = {
                "status": "skipped",
                "fact_count": existing_facts_count,
            }
        else:
            try:
                val_service = ValidationService(self.session)
                cand_stmt = select(CandidateFact).where(CandidateFact.version_id == version_id)
                cands_to_validate = list((await self.session.execute(cand_stmt)).scalars().all())
                val_stats = await val_service.validate_version_candidates(
                    candidates=cands_to_validate,
                    version_id=version_id,
                )
                stages["validate"] = {
                    "status": "completed",
                    "accepted_count": val_stats["accepted_count"],
                    "needs_review_count": val_stats["needs_review_count"],
                    "rejected_count": val_stats["rejected_count"],
                }
            except Exception as exc:
                stages["validate"] = {"status": "failed", "error": str(exc)}
                return self._build_result(company, version_id, stages, t_start, error=str(exc))

        # -------------------------------------------------------------
        # Stage 7: Graph Projection
        # -------------------------------------------------------------
        try:
            worker = OutboxWorker(get_graph_store())
            processed_count = await worker.run_pending(self.session)
            stages["graph_project"] = {
                "status": "completed",
                "events_processed": processed_count,
            }
        except Exception as exc:
            stages["graph_project"] = {"status": "failed", "error": str(exc)}
            return self._build_result(company, version_id, stages, t_start, error=str(exc))

        return self._build_result(company, version_id, stages, t_start)

    def _build_result(
        self,
        company: Company,
        version_id: str,
        stages: dict[str, dict[str, Any]],
        t_start: float,
        error: str | None = None,
    ) -> dict[str, Any]:
        elapsed = round(time.time() - t_start, 2)
        return {
            "company_id": company.company_id,
            "company_name": company.canonical_name,
            "version_id": version_id,
            "stages": stages,
            "review_queue_url": "/admin/review",
            "error": error,
            "time_taken_seconds": elapsed,
        }

