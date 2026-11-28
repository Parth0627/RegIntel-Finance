from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.entities import Entity
from app.models.extraction import CandidateFact
from app.models.filings import Document, DocumentVersion
from app.repositories.public_facts_repository import PublicFactsRepository
from app.schemas.companies import (
    AdminCompanyCoverageItem,
    AdminCoverageResponse,
    CompanyCoverageResponse,
    CompanySearchItem,
    CompanySearchResponse,
    CoveredFilingItem,
    IngestionRequestResponse,
)
from app.schemas.facts import (
    CompanyFactsResponse,
    EvidenceDetailResponse,
    FactItemResponse,
    SourceSummaryItem,
)
from app.services.sector_groups import group_for_registry


class FactsService:
    """Service orchestrating public company queries, validated facts, and grounded evidence."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = PublicFactsRepository(session)

    async def search_companies(self, query: str | None = None) -> CompanySearchResponse:
        """Searches companies by name, alias, or CIN and provides covered filing summaries and coverage states."""
        records = await self.repo.search_companies(query)

        items = [
            CompanySearchItem(
                company_id=r["company_id"],
                canonical_name=r["canonical_name"],
                cin=r["cin"],
                isin=r["isin"],
                sector=r["sector"],
                sector_group=r.get("sector_group"),
                coverage_state=r.get("coverage_state", "NOT_INGESTED"),
                filing_count=r.get("filing_count", 0),
                accepted_fact_count=r.get("accepted_fact_count", 0),
                edge_count=r.get("edge_count", 0),
                last_updated=r.get("last_updated"),
                aliases=r["aliases"],
                covered_filings=[CoveredFilingItem(**f) for f in r["covered_filings"]],
            )
            for r in records
        ]
        return CompanySearchResponse(total_count=len(items), companies=items)

    async def get_company_coverage(self, identifier: str) -> CompanyCoverageResponse:
        """Calculates detailed coverage metrics and human-review status for a specific company."""
        company, _ = await self.repo.resolve_company(identifier)
        if not company:
            raise NotFoundError(f"Company '{identifier}' not found in registry", code="COMPANY_NOT_FOUND")

        cov = await self.repo.compute_company_coverage(company)
        return CompanyCoverageResponse(
            company_id=company.company_id,
            canonical_name=company.canonical_name,
            cin=company.cin,
            isin=company.isin,
            sector=company.sector,
            sector_group=group_for_registry(company.sector_group, company.sector, company.canonical_name),
            coverage_state=cov["coverage_state"],
            filing_count=cov["filing_count"],
            accepted_fact_count=cov["accepted_fact_count"],
            edge_count=cov["edge_count"],
            human_reviewed_fact_count=cov["human_reviewed_fact_count"],
            last_updated=cov["last_updated"],
            verification_date=cov["verification_date"],
        )

    async def create_ingestion_request(
        self,
        company_id: str,
        notes: str | None = None,
        requested_by: str = "user",
        requested_by_user_id: str | None = None,
    ) -> IngestionRequestResponse:
        """Records an ingestion request for an uningested registry company."""
        req = await self.repo.create_ingestion_request(
            company_id=company_id,
            notes=notes,
            requested_by=requested_by,
            requested_by_user_id=requested_by_user_id,
        )
        return IngestionRequestResponse(
            request_id=req.request_id,
            company_id=req.company_id,
            canonical_name=req.canonical_name,
            cin=req.cin,
            requested_by=req.requested_by,
            notes=req.notes,
            status=req.status.value if hasattr(req.status, "value") else str(req.status),
            created_at=req.created_at,
            updated_at=req.updated_at,
        )

    async def get_admin_coverage(self) -> AdminCoverageResponse:
        """Coverage matrix for every registered company (hidden ones too) and ingestion requests."""
        company_rows, requests = await self.repo.get_admin_coverage_data()
        comp_items = [AdminCompanyCoverageItem(**r) for r in company_rows]
        req_items = [
            IngestionRequestResponse(
                request_id=rq.request_id,
                company_id=rq.company_id,
                canonical_name=rq.canonical_name,
                cin=rq.cin,
                requested_by=rq.requested_by,
                notes=rq.notes,
                status=rq.status.value if hasattr(rq.status, "value") else str(rq.status),
                created_at=rq.created_at,
                updated_at=rq.updated_at,
            )
            for rq in requests
        ]
        return AdminCoverageResponse(
            total_companies=len(comp_items),
            companies=comp_items,
            ingestion_requests=req_items,
        )

    async def get_company_facts(
        self,
        identifier: str,
        relation_type: str | None = None,
        metric: str | None = None,
        period: str | None = None,
        basis: str | None = None,
        document_type: str | None = None,
        status: str = "ACCEPTED",
        include_all: bool = False,
        page: int = 1,
        size: int = 50,
    ) -> tuple[CompanyFactsResponse, list[dict[str, str]], list[str]]:
        """Queries validated facts for a company, producing warnings for conflicts
        or superseded versions.
        """
        company, entity = await self.repo.resolve_company(identifier)
        if not company and not entity:
            raise NotFoundError(f"Company '{identifier}' not found", code="COMPANY_NOT_FOUND")

        canonical_name = (
            company.canonical_name if company else (entity.canonical_name if entity else identifier)
        )
        company_id = company.company_id if company else (entity.entity_id if entity else identifier)

        total_count, facts = await self.repo.get_company_facts(
            company=company,
            entity=entity,
            relation_type=relation_type,
            metric=metric,
            period=period,
            basis=basis,
            document_type=document_type,
            status=status,
            include_all_statuses=include_all,
            page=page,
            size=size,
        )

        fact_items: list[FactItemResponse] = []
        all_evidence_ids: list[str] = []
        has_conflict = False
        has_superseded = False

        for fact in facts:
            # 1. Resolve subject label
            subj_label = canonical_name
            if fact.subject_entity_id:
                ent_stmt = select(Entity.canonical_name).where(
                    Entity.entity_id == fact.subject_entity_id
                )
                ent_res = await self.session.execute(ent_stmt)
                subj_res = ent_res.scalar_one_or_none()
                if subj_res:
                    subj_label = subj_res

            # 2. Resolve object label
            obj_label: str | None = None
            if fact.object_entity_id:
                ent_stmt = select(Entity.canonical_name).where(
                    Entity.entity_id == fact.object_entity_id
                )
                ent_res = await self.session.execute(ent_stmt)
                obj_label = ent_res.scalar_one_or_none()

            # 3. Resolve original mention text if candidate linked
            subj_mention: str | None = None
            obj_mention: str | None = None
            if fact.candidate_id:
                cand_stmt = select(CandidateFact).where(
                    CandidateFact.candidate_id == fact.candidate_id
                )
                cand_res = await self.session.execute(cand_stmt)
                cand = cand_res.scalar_one_or_none()
                if cand:
                    subj_mention = cand.subject_mention
                    obj_mention = cand.object_mention
            if not subj_mention:
                subj_mention = subj_label
            if not obj_mention and obj_label:
                obj_mention = obj_label

            # 4. Source Summary
            doc_stmt = (
                select(DocumentVersion, Document)
                .join(Document, DocumentVersion.document_id == Document.document_id)
                .where(DocumentVersion.version_id == fact.version_id)
            )
            doc_res = await self.session.execute(doc_stmt)
            doc_row = doc_res.first()

            doc_title = None
            ver_label = None
            doc_id = None
            filing_type_val = None
            if doc_row:
                ver, doc = doc_row
                doc_title = doc.title
                ver_label = ver.version_label
                doc_id = doc.document_id
                filing_type_val = (
                    doc.filing_type.value
                    if hasattr(doc.filing_type, "value")
                    else str(doc.filing_type)
                )

            evidence_ids = [e.evidence_id for e in (fact.evidence_items or [])]
            all_evidence_ids.extend(evidence_ids)

            first_page = fact.evidence_items[0].page if fact.evidence_items else None

            source_summary = SourceSummaryItem(
                document_id=doc_id,
                document_title=doc_title,
                filing_type=filing_type_val,
                version_id=fact.version_id,
                version_label=ver_label,
                page=first_page,
            )

            # 5. Conflict & Superseded Checks
            is_conflicting = await self.repo.check_is_conflicting(fact)
            if is_conflicting:
                has_conflict = True

            superseded_version = await self.repo.check_is_superseded(fact.version_id)
            if superseded_version:
                has_superseded = True

            fact_items.append(
                FactItemResponse(
                    fact_id=fact.fact_id,
                    subject=subj_label,
                    subject_entity_id=fact.subject_entity_id,
                    subject_mention=subj_mention,
                    relation=fact.relation_type,
                    object=obj_label,
                    object_entity_id=fact.object_entity_id,
                    object_mention=obj_mention,
                    value_numeric=fact.value_numeric,
                    unit=fact.unit,
                    period=fact.period,
                    basis=fact.basis,
                    status=fact.status.value if hasattr(fact.status, "value") else str(fact.status),
                    evidence_ids=evidence_ids,
                    source_summary=source_summary,
                    conflict=is_conflicting,
                    superseded_by=superseded_version,
                    created_at=fact.created_at,
                )
            )

        # Assemble warnings
        warnings: list[dict[str, str]] = []
        if has_conflict:
            warnings.append(
                {
                    "code": "CONFLICTING_VALUES",
                    "message": (
                        "Multiple conflicting fact observations exist across document versions."
                    ),
                }
            )
        if has_superseded:
            warnings.append(
                {
                    "code": "SUPERSEDED_VERSION",
                    "message": "One or more facts originate from a superseded document version.",
                }
            )

        response = CompanyFactsResponse(
            company_id=company_id,
            canonical_name=canonical_name,
            total_count=total_count,
            page=page,
            size=size,
            facts=fact_items,
        )
        return response, warnings, list(set(all_evidence_ids))

    async def get_evidence_detail(self, evidence_id: str) -> EvidenceDetailResponse:
        """Retrieves verified evidence details by evidence ID."""
        detail = await self.repo.get_evidence_detail(evidence_id)
        if not detail:
            raise NotFoundError(f"Evidence '{evidence_id}' not found", code="EVIDENCE_NOT_FOUND")

        return EvidenceDetailResponse(**detail)
