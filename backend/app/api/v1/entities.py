"""Entity Resolution and Entity Registry API Endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.envelope import ResponseEnvelope, ok_response
from app.core.errors import NotFoundError, ValidationError
from app.db.session import get_db_session
from app.models.entities import AliasStatus
from app.repositories.entity_repository import EntityRepository
from app.schemas.entities import (
    BatchResolutionResponse,
    EntityAliasItem,
    EntityResponse,
    MergeEntityRequest,
    MergeEntityResponse,
    ResolutionDecisionItem,
    ResolveMentionRequest,
)
from app.services.m1_extraction.entity_resolver import EntityResolutionService
from app.api.deps_auth import public, require_admin

router = APIRouter(tags=["Entities"])


@router.post(
    "/entities/resolve",
    response_model=ResponseEnvelope[BatchResolutionResponse],
    status_code=status.HTTP_200_OK,
    summary="Resolve batch entity mentions", dependencies=[Depends(require_admin)],
)
async def resolve_mentions(
    request: ResolveMentionRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResponseEnvelope[BatchResolutionResponse]:
    """Resolves raw mentions into canonical entities, fuzzy suggestions, or new entities."""
    repo = EntityRepository(session)
    service = EntityResolutionService(repo)

    # Ensure pilot seeds exist
    await repo.seed_pilot_entities()

    decisions = await service.resolve_mentions_batch(request.mentions)
    await session.commit()

    decision_items: list[ResolutionDecisionItem] = []
    auto_resolved = 0
    needs_review = 0

    for d in decisions:
        if d.status.value == "AUTO_RESOLVED":
            auto_resolved += 1
        else:
            needs_review += 1

        canonical_name: str | None = None
        entity_type = None
        if d.candidate_entity_id:
            ent = await repo.get_entity_by_id(d.candidate_entity_id)
            if ent:
                canonical_name = ent.canonical_name
                entity_type = ent.entity_type

        decision_items.append(
            ResolutionDecisionItem(
                decision_id=d.decision_id,
                mention_text=d.mention_text,
                candidate_entity_id=d.candidate_entity_id,
                canonical_name=canonical_name,
                entity_type=entity_type,
                method=d.method,
                score=d.score,
                status=d.status,
                decided_by=d.decided_by,
                decided_at=d.decided_at,
                details=d.details,
            )
        )

    response = BatchResolutionResponse(
        decisions=decision_items,
        total_count=len(decision_items),
        auto_resolved_count=auto_resolved,
        needs_review_count=needs_review,
    )
    return ok_response(response)


@router.get(
    "/entities/{entity_id}",
    response_model=ResponseEnvelope[EntityResponse],
    status_code=status.HTTP_200_OK,
    summary="Get canonical entity with aliases", dependencies=[Depends(public)],
)
async def get_entity(
    entity_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResponseEnvelope[EntityResponse]:
    """Retrieves an entity and all associated aliases by ID."""
    repo = EntityRepository(session)
    ent = await repo.get_entity_by_id(entity_id)
    if not ent:
        raise NotFoundError("Entity", entity_id)

    alias_items = [
        EntityAliasItem(
            alias_id=a.alias_id,
            entity_id=a.entity_id,
            alias_text=a.alias_text,
            normalized_alias=a.normalized_alias,
            status=a.status,
            source_evidence_id=a.source_evidence_id,
            created_at=a.created_at,
        )
        for a in (ent.aliases or [])
    ]

    response = EntityResponse(
        entity_id=ent.entity_id,
        entity_type=ent.entity_type,
        canonical_name=ent.canonical_name,
        cin=ent.cin,
        isin=ent.isin,
        status=ent.status,
        aliases=alias_items,
        created_at=ent.created_at,
    )
    return ok_response(response)


@router.get(
    "/entity-aliases",
    response_model=ResponseEnvelope[list[EntityAliasItem]],
    status_code=status.HTTP_200_OK,
    summary="List entity aliases filtered by review status", dependencies=[Depends(require_admin)],
)
async def list_entity_aliases(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: AliasStatus = Query(AliasStatus.PENDING, alias="status"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> ResponseEnvelope[list[EntityAliasItem]]:
    """Lists aliases for human review (defaults to PENDING status)."""
    repo = EntityRepository(session)
    if status_filter == AliasStatus.PENDING:
        aliases = await repo.get_pending_aliases(limit=limit, offset=offset)
    else:
        # Generic query if non-pending requested
        from sqlalchemy import select

        from app.models.entities import EntityAlias

        stmt = (
            select(EntityAlias)
            .where(EntityAlias.status == status_filter)
            .order_by(EntityAlias.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        res = await session.execute(stmt)
        aliases = res.scalars().all()

    items = [
        EntityAliasItem(
            alias_id=a.alias_id,
            entity_id=a.entity_id,
            alias_text=a.alias_text,
            normalized_alias=a.normalized_alias,
            status=a.status,
            source_evidence_id=a.source_evidence_id,
            created_at=a.created_at,
        )
        for a in aliases
    ]
    return ok_response(items)


@router.post(
    "/entity-aliases/{alias_id}/approve",
    response_model=ResponseEnvelope[EntityAliasItem],
    status_code=status.HTTP_200_OK,
    summary="Approve a pending entity alias", dependencies=[Depends(require_admin)],
)
async def approve_alias(
    alias_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResponseEnvelope[EntityAliasItem]:
    """Approves an alias so future resolutions auto-resolve immediately."""
    repo = EntityRepository(session)
    alias = await repo.approve_alias(alias_id)
    if not alias:
        raise NotFoundError("EntityAlias", alias_id)
    await session.commit()

    return ok_response(
        EntityAliasItem(
            alias_id=alias.alias_id,
            entity_id=alias.entity_id,
            alias_text=alias.alias_text,
            normalized_alias=alias.normalized_alias,
            status=alias.status,
            source_evidence_id=alias.source_evidence_id,
            created_at=alias.created_at,
        )
    )


@router.post(
    "/entities/merge",
    response_model=ResponseEnvelope[MergeEntityResponse],
    status_code=status.HTTP_200_OK,
    summary="Merge source entity into target entity with audit trail", dependencies=[Depends(require_admin)],
)
async def merge_entities(
    request: MergeEntityRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResponseEnvelope[MergeEntityResponse]:
    """Merges a duplicate entity into a target canonical entity."""
    repo = EntityRepository(session)
    try:
        audit = await repo.merge_entities(
            source_entity_id=request.source_entity_id,
            target_entity_id=request.target_entity_id,
            decided_by=request.decided_by,
        )
        await session.commit()
    except ValueError as e:
        raise ValidationError(str(e)) from e

    response = MergeEntityResponse(
        merge_id=audit.merge_id,
        source_entity_id=audit.source_entity_id,
        target_entity_id=audit.target_entity_id,
        moved_aliases_count=len(audit.moved_alias_ids),
        decided_at=audit.decided_at,
    )
    return ok_response(response)
