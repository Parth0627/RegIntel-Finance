"""Public Company and Facts API Endpoints for M2-M4 consumption."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.envelope import ResponseEnvelope, create_envelope, ok_response
from app.db.session import get_db_session
from app.schemas.companies import CompanyCoverageResponse, CompanySearchResponse
from app.schemas.facts import CompanyFactsResponse
from app.schemas.graph import GraphSubgraphResponse
from app.services.m1_facts.facts_service import FactsService
from app.services.m1_graph.graph_service import GraphService
from app.api.deps_auth import public

# Read-only, open to everyone
router = APIRouter(prefix="/companies", tags=["Companies & Public Facts"], dependencies=[Depends(public)])


@router.get(
    "",
    response_model=ResponseEnvelope[CompanySearchResponse],
    status_code=status.HTTP_200_OK,
    summary="Search companies by name, alias, or CIN",
)
async def search_companies(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    query: str | None = Query(
        None, description="Search term for canonical name, approved alias, or CIN"
    ),
) -> ResponseEnvelope[CompanySearchResponse]:
    """Returns canonical company IDs, names, sector, and registered covered filings."""
    service = FactsService(session)
    response = await service.search_companies(query)
    return ok_response(data=response)


@router.get(
    "/{company_id}/coverage",
    response_model=ResponseEnvelope[CompanyCoverageResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve pipeline coverage and human-review state for a company",
)
async def get_company_coverage(
    company_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResponseEnvelope[CompanyCoverageResponse]:
    """Returns coverage state (VERIFIED, AUTO_EXTRACTED, INGESTING, NOT_INGESTED), fact counts, and review dates."""
    service = FactsService(session)
    coverage = await service.get_company_coverage(company_id)
    return ok_response(data=coverage)


@router.get(
    "/{company_id}/facts",
    response_model=ResponseEnvelope[CompanyFactsResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve validated corporate facts and financial metrics for a company",
)
async def get_company_facts(
    company_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    relation_type: str | None = Query(
        None, description="Filter by relation type (e.g. SUBSIDIARY_OF, OWNS)"
    ),
    metric: str | None = Query(
        None,
        description="Filter by financial metric name (e.g. REVENUE_FROM_OPERATIONS)",
    ),
    period: str | None = Query(None, description="Filter by fiscal period (e.g. FY2024)"),
    basis: str | None = Query(
        None, description="Filter by reporting basis (consolidated / standalone)"
    ),
    document_type: str | None = Query(None, description="Filter by filing type (e.g. DRHP, RHP)"),
    status_filter: str = Query(
        "ACCEPTED",
        alias="status",
        description="Fact status filter (defaults to ACCEPTED; non-accepted facts are excluded)",
    ),
    include_all: bool = Query(
        False, description="Admin flag to include all statuses regardless of status filter"
    ),
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    size: int = Query(50, ge=1, le=500, description="Items per page"),
) -> ResponseEnvelope[CompanyFactsResponse]:
    """Exposes only validated facts and evidence IDs according to the public M1 contract."""
    service = FactsService(session)
    response, warnings, evidence_ids = await service.get_company_facts(
        identifier=company_id,
        relation_type=relation_type,
        metric=metric,
        period=period,
        basis=basis,
        document_type=document_type,
        status=status_filter,
        include_all=include_all,
        page=page,
        size=size,
    )
    return ok_response(
        data=response,
        warnings=warnings,
        evidence_ids=evidence_ids,
    )


@router.get(
    "/{company_id}/graph",
    response_model=ResponseEnvelope[GraphSubgraphResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve rebuildable Cytoscape graph neighborhood for an entity",
)
async def get_company_graph(
    company_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    hops: int = Query(1, ge=1, le=2, description="Neighborhood traversal depth (1 or 2 hops)"),
    relations: str | None = Query(
        None, description="Comma-separated relationship types (e.g. PROMOTER_OF,SUBSIDIARY_OF)"
    ),
    period: str | None = Query(None, description="Filter edges by fiscal period (e.g. FY2024)"),
    limit: int = Query(100, ge=1, le=150, description="Maximum nodes/edges to return"),
) -> ResponseEnvelope[GraphSubgraphResponse]:
    """Exposes Cytoscape-compatible graph neighborhood backed by the rebuildable projection."""
    service = GraphService()
    allowed = [r.strip().upper() for r in relations.split(",") if r.strip()] if relations else None
    response, evidence_ids, is_stale, warnings = await service.get_subgraph(
        session=session,
        identifier=company_id,
        hops=hops,
        allowed_relations=allowed,
        period=period,
        limit=limit,
    )
    status_str = "stale" if is_stale else "ok"
    return create_envelope(
        status=status_str,
        data=response,
        warnings=warnings,
        evidence_ids=evidence_ids,
    )
