from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, distinct, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import Entity, EntityAlias
from app.models.extraction import CandidateFact, ExtractionRun, ExtractionRunStatus
from app.models.filings import (
    Company,
    CoverageState,
    Document,
    DocumentVersion,
    DocumentVersionStatus,
    IngestionRequest,
)
from app.models.review import ReviewDecision, ReviewItem, ReviewStatus
from app.models.validation import Evidence, Fact, FactStatus
from app.services.sector_groups import group_for_registry


class PublicFactsRepository:
    """Repository handling read queries for the public facts, companies, and evidence API."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def compute_company_coverage(self, comp: Company) -> dict[str, Any]:
        """Calculates dynamic coverage state, fact counts, and last updated timestamps."""
        versions = [v for doc in (comp.documents or []) for v in (doc.versions or [])]
        filing_count = len(versions)
        version_ids = [v.version_id for v in versions]

        # Locate corresponding Entity if present
        ent_stmt = select(Entity.entity_id).where(
            (Entity.cin == comp.cin) if comp.cin else (func.lower(Entity.canonical_name) == comp.canonical_name.lower())
        )
        ent_res = await self.session.execute(ent_stmt)
        entity_id = ent_res.scalars().first()

        # Build fact ownership filter: fact linked via filing version OR via company subject entity
        fact_clauses = []
        if version_ids:
            fact_clauses.append(Fact.version_id.in_(version_ids))
        if entity_id:
            fact_clauses.append(Fact.subject_entity_id == entity_id)

        # 1. Check if an ingestion or extraction pipeline job is active
        is_ingesting = any(
            v.status in (DocumentVersionStatus.REGISTERED, DocumentVersionStatus.PARSING)
            for v in versions
        )
        if not is_ingesting and version_ids:
            run_stmt = select(func.count(ExtractionRun.run_id)).where(
                ExtractionRun.version_id.in_(version_ids),
                ExtractionRun.status.in_([ExtractionRunStatus.PENDING, ExtractionRunStatus.RUNNING]),
            )
            run_res = await self.session.execute(run_stmt)
            if (run_res.scalar() or 0) > 0:
                is_ingesting = True

        if not fact_clauses:
            return {
                "coverage_state": CoverageState.INGESTING.value if is_ingesting else CoverageState.NOT_INGESTED.value,
                "filing_count": filing_count,
                "accepted_fact_count": 0,
                "edge_count": 0,
                "human_reviewed_fact_count": 0,
                "last_updated": comp.created_at.isoformat() if comp.created_at else None,
                "verification_date": None,
            }

        # 2. Accepted facts count and last fact timestamp
        facts_stmt = select(
            func.count(Fact.fact_id).label("total_accepted"),
            func.max(Fact.created_at).label("last_fact_time"),
        ).where(
            or_(*fact_clauses),
            Fact.status == FactStatus.ACCEPTED,
        )
        facts_res = await self.session.execute(facts_stmt)
        facts_row = facts_res.one_or_none()
        accepted_fact_count = facts_row[0] if facts_row and facts_row[0] is not None else 0
        last_fact_time = facts_row[1] if facts_row else None

        # 3. Knowledge graph edge count (relational facts with object entities)
        edges_stmt = select(func.count(Fact.fact_id)).where(
            or_(*fact_clauses),
            Fact.status == FactStatus.ACCEPTED,
            Fact.object_entity_id.isnot(None),
        )
        edges_res = await self.session.execute(edges_stmt)
        edge_count = edges_res.scalar() or 0

        # 4. Human-reviewed facts count
        reviewed_stmt = select(
            func.count(distinct(Fact.fact_id)),
            func.max(ReviewDecision.decided_at),
        ).select_from(Fact).outerjoin(
            ReviewItem, ReviewItem.fact_id == Fact.fact_id
        ).outerjoin(
            ReviewDecision, ReviewDecision.review_id == ReviewItem.review_id
        ).where(
            or_(*fact_clauses),
            Fact.status == FactStatus.ACCEPTED,
            or_(
                ReviewItem.status == ReviewStatus.RESOLVED,
                ReviewDecision.decision_id.isnot(None),
            ),
        )
        reviewed_res = await self.session.execute(reviewed_stmt)
        rev_row = reviewed_res.one_or_none()
        human_reviewed_count = rev_row[0] if rev_row and rev_row[0] is not None else 0
        last_decision_time = rev_row[1] if rev_row else None

        # 5. Determine overall coverage state
        if is_ingesting:
            coverage_state = CoverageState.INGESTING.value
        elif accepted_fact_count == 0:
            coverage_state = CoverageState.NOT_INGESTED.value
        elif human_reviewed_count >= accepted_fact_count:
            coverage_state = CoverageState.VERIFIED.value
        else:
            coverage_state = CoverageState.AUTO_EXTRACTED.value

        # Determine last updated timestamp safely with timezone normalization
        def _to_utc(dt: Any) -> Any:
            if dt is None:
                return None
            if isinstance(dt, str):
                try:
                    dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
                except Exception:
                    return None
            if isinstance(dt, datetime):
                if dt.tzinfo is not None:
                    return dt.astimezone(timezone.utc)
                return dt.replace(tzinfo=timezone.utc)
            return None

        raw_dates = [comp.created_at, last_fact_time, last_decision_time] + [v.ingested_at for v in versions if v.ingested_at]
        valid_dates = [_to_utc(d) for d in raw_dates if d is not None]
        last_updated_dt = max(valid_dates) if valid_dates else None

        return {
            "coverage_state": coverage_state,
            "filing_count": filing_count,
            "accepted_fact_count": accepted_fact_count,
            "edge_count": edge_count,
            "human_reviewed_fact_count": human_reviewed_count,
            "last_updated": last_updated_dt.isoformat() if last_updated_dt else None,
            "verification_date": last_decision_time.isoformat() if (coverage_state == CoverageState.VERIFIED.value and last_decision_time) else None,
        }

    async def search_companies(self, query: str | None = None) -> list[dict[str, Any]]:
        """Searches companies by name, alias, CIN, or sector and retrieves covered filings and coverage state."""
        stmt = (
            select(Company)
            .options(
                selectinload(Company.documents).selectinload(Document.versions),
            )
            .where(Company.is_active.is_(True))
            .order_by(Company.canonical_name)
        )

        if query and query.strip():
            clean_q = f"%{query.strip().lower()}%"

            # Match entities with matching aliases
            alias_subq = (
                select(Entity.canonical_name)
                .join(EntityAlias, Entity.entity_id == EntityAlias.entity_id)
                .where(
                    or_(
                        EntityAlias.normalized_alias.ilike(clean_q),
                        EntityAlias.alias_text.ilike(clean_q),
                    )
                )
            )
            alias_res = await self.session.execute(alias_subq)
            matching_names = [r[0] for r in alias_res.fetchall() if r[0]]

            conditions = [
                func.lower(Company.canonical_name).like(clean_q),
                func.lower(Company.cin).like(clean_q),
                func.lower(Company.isin).like(clean_q),
                func.lower(Company.sector).like(clean_q),
                func.lower(Company.sector_group).like(clean_q),
            ]
            if matching_names:
                conditions.append(Company.canonical_name.in_(matching_names))

            # Also match the shared sector group names (e.g. "Power and renewables").
            q_raw = query.strip().lower()
            all_companies = (
                await self.session.execute(select(Company).where(Company.is_active.is_(True)))
            ).scalars().all()
            group_names = [
                c.canonical_name
                for c in all_companies
                if q_raw in group_for_registry(c.sector_group, c.sector, c.canonical_name).lower()
            ]
            if group_names:
                conditions.append(Company.canonical_name.in_(group_names))

            stmt = stmt.where(or_(*conditions))

        result = await self.session.execute(stmt)
        companies = result.scalars().all()

        results: list[dict[str, Any]] = []
        for comp in companies:
            # Query approved aliases for this company via Entity table
            aliases: list[str] = []
            ent_stmt = select(Entity).options(selectinload(Entity.aliases)).where(
                (Entity.cin == comp.cin) if comp.cin else (Entity.canonical_name == comp.canonical_name)
            )
            ent_res = await self.session.execute(ent_stmt)
            ent = ent_res.scalars().first()
            if ent and ent.aliases:
                aliases = [a.alias_text for a in ent.aliases]

            covered_filings: list[dict[str, Any]] = []
            for doc in comp.documents or []:
                for ver in doc.versions or []:
                    covered_filings.append(
                        {
                            "document_id": doc.document_id,
                            "version_id": ver.version_id,
                            "filing_type": doc.filing_type.value
                            if hasattr(doc.filing_type, "value")
                            else str(doc.filing_type),
                            "title": doc.title,
                            "version_label": ver.version_label,
                            "status": ver.status.value
                            if hasattr(ver.status, "value")
                            else str(ver.status),
                            "storage_ref": ver.storage_ref,
                        }
                    )

            # Compute coverage dynamically
            cov = await self.compute_company_coverage(comp)

            results.append(
                {
                    "company_id": comp.company_id,
                    "canonical_name": comp.canonical_name,
                    "cin": comp.cin,
                    "isin": comp.isin,
                    "sector": comp.sector,
                    "sector_group": group_for_registry(comp.sector_group, comp.sector, comp.canonical_name),
                    "coverage_state": cov["coverage_state"],
                    "filing_count": cov["filing_count"],
                    "accepted_fact_count": cov["accepted_fact_count"],
                    "edge_count": cov["edge_count"],
                    "last_updated": cov["last_updated"],
                    "aliases": aliases,
                    "covered_filings": covered_filings,
                }
            )

        return results

    async def resolve_company(self, identifier: str) -> tuple[Company | None, Entity | None]:
        """Resolves identifier to a Company and/or Entity by ID, CIN, or canonical name."""
        clean_id = identifier.strip()

        # 1. Direct Company match
        stmt_comp = (
            select(Company)
            .options(selectinload(Company.documents).selectinload(Document.versions))
            .where(
                or_(
                    Company.company_id == clean_id,
                    Company.cin == clean_id,
                    func.lower(Company.canonical_name) == clean_id.lower(),
                )
            )
        )
        res_comp = await self.session.execute(stmt_comp)
        company = res_comp.scalar_one_or_none()

        # 2. Match Entity
        stmt_ent = select(Entity).where(
            or_(
                Entity.entity_id == clean_id,
                Entity.cin == clean_id,
                func.lower(Entity.canonical_name) == clean_id.lower(),
            )
        )
        res_ent = await self.session.execute(stmt_ent)
        entity = res_ent.scalar_one_or_none()

        # If entity found and company not found, try to locate company by entity CIN
        if not company and entity and entity.cin:
            stmt_comp_cin = (
                select(Company)
                .options(selectinload(Company.documents).selectinload(Document.versions))
                .where(Company.cin == entity.cin)
            )
            res_comp_cin = await self.session.execute(stmt_comp_cin)
            company = res_comp_cin.scalar_one_or_none()

        # If company found and entity not found, try to locate entity by company CIN
        if not entity and company and company.cin:
            stmt_ent_cin = select(Entity).where(Entity.cin == company.cin)
            res_ent_cin = await self.session.execute(stmt_ent_cin)
            entity = res_ent_cin.scalar_one_or_none()

        return company, entity

    async def get_company_facts(
        self,
        company: Company | None,
        entity: Entity | None,
        relation_type: str | None = None,
        metric: str | None = None,
        period: str | None = None,
        basis: str | None = None,
        document_type: str | None = None,
        status: str = "ACCEPTED",
        include_all_statuses: bool = False,
        page: int = 1,
        size: int = 50,
    ) -> tuple[int, Sequence[Fact]]:
        """Queries facts for a target company filtered by ontology type, period, basis,
        and document.
        """
        # Collect relevant document version IDs for the company
        version_ids: list[str] = []
        if company and company.documents:
            for doc in company.documents:
                for ver in doc.versions or []:
                    version_ids.append(ver.version_id)

        entity_id = entity.entity_id if entity else None

        # Build base filter: either fact was extracted from one of company's filing versions
        # OR the fact's subject_entity_id matches the company entity
        ownership_clauses = []
        if version_ids:
            ownership_clauses.append(Fact.version_id.in_(version_ids))
        if entity_id:
            ownership_clauses.append(Fact.subject_entity_id == entity_id)

        if not ownership_clauses:
            return 0, []

        query = (
            select(Fact)
            .options(
                selectinload(Fact.evidence_items),
            )
            .where(or_(*ownership_clauses))
        )

        # Status filter
        if not include_all_statuses:
            if status and status.upper() != "ALL":
                query = query.where(Fact.status == status.upper())
            else:
                query = query.where(Fact.status == FactStatus.ACCEPTED)

        # Relation or Metric filter
        target_relation = relation_type or metric
        if target_relation:
            query = query.where(Fact.relation_type.ilike(target_relation.strip()))

        # Period filter
        if period:
            query = query.where(Fact.period.ilike(period.strip()))

        # Basis filter
        if basis:
            query = query.where(Fact.basis.ilike(basis.strip()))

        # Document type filter
        if document_type:
            query = (
                query.join(DocumentVersion, Fact.version_id == DocumentVersion.version_id)
                .join(Document, DocumentVersion.document_id == Document.document_id)
                .where(Document.filing_type == document_type.upper())
            )

        # Count total
        count_stmt = select(func.count()).select_from(query.subquery())
        total_res = await self.session.execute(count_stmt)
        total_count = total_res.scalar_one() or 0

        # Paginate
        offset = (max(1, page) - 1) * max(1, size)
        query = query.order_by(desc(Fact.created_at)).offset(offset).limit(size)

        result = await self.session.execute(query)
        facts = result.scalars().all()
        return total_count, facts

    async def get_evidence_detail(self, evidence_id: str) -> dict[str, Any] | None:
        """Retrieves grounded evidence span with document version and filing title metadata."""
        stmt = (
            select(Evidence, DocumentVersion, Document)
            .join(DocumentVersion, Evidence.version_id == DocumentVersion.version_id)
            .join(Document, DocumentVersion.document_id == Document.document_id)
            .where(Evidence.evidence_id == evidence_id)
        )
        res = await self.session.execute(stmt)
        row = res.first()
        if not row:
            return None

        evidence, version, document = row
        return {
            "evidence_id": evidence.evidence_id,
            "doc_id": document.document_id,
            "version_id": version.version_id,
            "document_title": document.title,
            "version_label": version.version_label,
            "page": evidence.page,
            "bbox": evidence.bbox,
            "quote": evidence.quote,
            "section_path": evidence.section_path,
            "table_id": evidence.table_id,
            "cell_ref": evidence.cell_ref,
            "pdf_url": f"/v1/filings/{version.version_id}/pdf#page={evidence.page}",
            "page_image_url": f"/v1/evidence/{evidence.evidence_id}/page-image",
        }

    async def check_is_conflicting(self, fact: Fact) -> bool:
        """Checks if there are conflicting facts across versions for this subject and relation."""
        if fact.status == FactStatus.CONFLICT:
            return True

        stmt = select(func.count(Fact.fact_id)).where(
            Fact.subject_entity_id == fact.subject_entity_id,
            Fact.relation_type == fact.relation_type,
            Fact.period == fact.period,
            Fact.basis == fact.basis,
            Fact.fact_id != fact.fact_id,
            Fact.value_numeric != fact.value_numeric,
        )
        res = await self.session.execute(stmt)
        diff_count = res.scalar_one() or 0
        return diff_count > 0

    async def check_is_superseded(self, version_id: str) -> str | None:
        """Checks if a document version is superseded by a newer version."""
        stmt = select(DocumentVersion.version_id).where(
            DocumentVersion.supersedes_version_id == version_id
        )
        res = await self.session.execute(stmt)
        successor = res.scalar_one_or_none()
        return successor

    async def get_admin_coverage_data(self) -> tuple[list[dict[str, Any]], list[IngestionRequest]]:
        """Retrieves comprehensive pipeline coverage statistics across all registry companies."""
        stmt = (
            select(Company)
            .options(
                selectinload(Company.documents).selectinload(Document.versions),
            )
            .order_by(Company.canonical_name)
        )
        res = await self.session.execute(stmt)
        companies = res.scalars().all()

        company_rows: list[dict[str, Any]] = []
        for comp in companies:
            cov = await self.compute_company_coverage(comp)

            # Extra admin counts: candidates, needs_review, rejected
            v_ids = [v.version_id for doc in (comp.documents or []) for v in (doc.versions or [])]
            ent_stmt = select(Entity.entity_id).where(
                (Entity.cin == comp.cin) if comp.cin else (func.lower(Entity.canonical_name) == comp.canonical_name.lower())
            )
            entity_id = (await self.session.execute(ent_stmt)).scalars().first()
            fact_clauses = []
            if v_ids:
                fact_clauses.append(Fact.version_id.in_(v_ids))
            if entity_id:
                fact_clauses.append(Fact.subject_entity_id == entity_id)

            if v_ids:
                cand_stmt = (
                    select(func.count(CandidateFact.candidate_id))
                    .join(ExtractionRun, CandidateFact.run_id == ExtractionRun.run_id)
                    .where(ExtractionRun.version_id.in_(v_ids))
                )
                cand_res = await self.session.execute(cand_stmt)
                cand_count = cand_res.scalar() or 0
            else:
                cand_count = 0

            if fact_clauses:
                nr_stmt = select(func.count(Fact.fact_id)).where(
                    or_(*fact_clauses),
                    Fact.status == FactStatus.NEEDS_REVIEW,
                )
                nr_res = await self.session.execute(nr_stmt)
                nr_count = nr_res.scalar() or 0

                rej_stmt = select(func.count(Fact.fact_id)).where(
                    or_(*fact_clauses),
                    Fact.status == FactStatus.REJECTED,
                )
                rej_res = await self.session.execute(rej_stmt)
                rej_count = rej_res.scalar() or 0
            else:
                nr_count = 0
                rej_count = 0

            # Determine human-friendly pipeline stage
            if cov["coverage_state"] == CoverageState.VERIFIED.value:
                pipeline_stage = "VERIFIED"
            elif cov["coverage_state"] == CoverageState.AUTO_EXTRACTED.value:
                pipeline_stage = "VALIDATED"
            elif cov["coverage_state"] == CoverageState.INGESTING.value:
                pipeline_stage = "INGESTING"
            elif cov["filing_count"] > 0:
                pipeline_stage = "PARSED"
            else:
                pipeline_stage = "REGISTERED"

            company_rows.append(
                {
                    "company_id": comp.company_id,
                    "canonical_name": comp.canonical_name,
                    "is_active": bool(getattr(comp, "is_active", True)),
                    "sector_group": group_for_registry(comp.sector_group, comp.sector, comp.canonical_name),
                    "cin": comp.cin,
                    "isin": comp.isin,
                    "coverage_state": cov["coverage_state"],
                    "pipeline_stage": pipeline_stage,
                    "filings_count": cov["filing_count"],
                    "candidates_count": cand_count,
                    "candidate_count": cand_count,
                    "accepted_facts_count": cov["accepted_fact_count"],
                    "accepted_count": cov["accepted_fact_count"],
                    "needs_review_count": nr_count,
                    "rejected_count": rej_count,
                    "edges_count": cov["edge_count"],
                    "last_updated": cov["last_updated"],
                }
            )

        # Get all ingestion requests
        req_stmt = select(IngestionRequest).order_by(desc(IngestionRequest.created_at))
        req_res = await self.session.execute(req_stmt)
        requests = list(req_res.scalars().all())

        return company_rows, requests

    async def create_ingestion_request(
        self,
        company_id: str,
        notes: str | None = None,
        requested_by: str = "user",
        requested_by_user_id: str | None = None,
    ) -> IngestionRequest:
        """Records an end-user request to ingest regulatory filings for an uningested company."""
        from uuid import uuid4

        stmt = select(Company).where(Company.company_id == company_id)
        res = await self.session.execute(stmt)
        company = res.scalar_one_or_none()
        if not company:
            from app.core.errors import NotFoundError

            raise NotFoundError(f"Company ID '{company_id}' not found", code="COMPANY_NOT_FOUND")

        request_item = IngestionRequest(
            request_id=str(uuid4()),
            company_id=company.company_id,
            canonical_name=company.canonical_name,
            cin=company.cin,
            requested_by=requested_by,
            requested_by_user_id=requested_by_user_id,
            notes=notes,
        )
        self.session.add(request_item)
        await self.session.commit()
        await self.session.refresh(request_item)
        return request_item
