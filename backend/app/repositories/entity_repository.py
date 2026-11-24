"""Entity Repository for database access and transactional operations."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import (
    AliasStatus,
    Entity,
    EntityAlias,
    EntityMergeAudit,
    EntityStatus,
    EntityType,
    ResolutionDecision,
    ResolutionMethod,
    ResolutionStatus,
)
from app.models.extraction import CandidateFact
from app.services.m1_extraction.normalizer import normalize_mention


class EntityRepository:
    """Manages transactional database operations for entities, aliases, and decisions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_entity_by_id(self, entity_id: str) -> Entity | None:
        stmt = (
            select(Entity)
            .options(selectinload(Entity.aliases))
            .where(Entity.entity_id == entity_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_entity_by_cin(self, cin: str) -> Entity | None:
        if not cin:
            return None
        stmt = (
            select(Entity)
            .options(selectinload(Entity.aliases))
            .where(Entity.cin == cin.strip().upper())
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_entity_by_isin(self, isin: str) -> Entity | None:
        if not isin:
            return None
        stmt = (
            select(Entity)
            .options(selectinload(Entity.aliases))
            .where(Entity.isin == isin.strip().upper())
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_entity_by_canonical_name(self, name: str) -> Entity | None:
        if not name:
            return None
        stmt = (
            select(Entity)
            .options(selectinload(Entity.aliases))
            .where(Entity.canonical_name == name.strip())
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_approved_alias_match(
        self, normalized_text: str
    ) -> tuple[EntityAlias, Entity] | None:
        """Finds an approved alias matching the normalized mention text."""
        stmt = (
            select(EntityAlias, Entity)
            .join(Entity, EntityAlias.entity_id == Entity.entity_id)
            .where(
                EntityAlias.normalized_alias == normalized_text,
                EntityAlias.status == AliasStatus.APPROVED,
            )
        )
        result = await self.session.execute(stmt)
        row = result.first()
        if row:
            return row[0], row[1]
        return None

    async def get_all_approved_aliases_with_entities(
        self,
    ) -> Sequence[tuple[EntityAlias, Entity]]:
        """Retrieves all approved aliases for fuzzy matching candidate pool."""
        stmt = (
            select(EntityAlias, Entity)
            .join(Entity, EntityAlias.entity_id == Entity.entity_id)
            .where(EntityAlias.status == AliasStatus.APPROVED)
        )
        result = await self.session.execute(stmt)
        return result.all()

    async def create_entity(
        self,
        canonical_name: str,
        entity_type: EntityType = EntityType.COMPANY,
        cin: str | None = None,
        isin: str | None = None,
        status: EntityStatus = EntityStatus.APPROVED,
        entity_id: str | None = None,
    ) -> Entity:
        """Creates a new canonical entity."""
        ent = Entity(
            entity_id=entity_id or str(uuid.uuid4()),
            entity_type=entity_type,
            canonical_name=canonical_name.strip(),
            cin=cin.strip().upper() if cin else None,
            isin=isin.strip().upper() if isin else None,
            status=status,
            created_at=datetime.now(UTC),
        )
        ent.aliases = []
        self.session.add(ent)
        await self.session.flush()
        return ent

    async def add_alias(
        self,
        entity_id: str,
        alias_text: str,
        status: AliasStatus = AliasStatus.APPROVED,
        source_evidence_id: str | None = None,
        alias_id: str | None = None,
        source: str | None = None,
    ) -> EntityAlias:
        """Adds an alias to an existing entity, automatically computing normalized_alias."""
        norm = normalize_mention(alias_text).normalized_text
        alias = EntityAlias(
            alias_id=alias_id or str(uuid.uuid4()),
            entity_id=entity_id,
            alias_text=alias_text.strip(),
            normalized_alias=norm,
            status=status,
            source_evidence_id=source_evidence_id or source,
            created_at=datetime.now(UTC),
        )
        self.session.add(alias)
        await self.session.flush()
        return alias

    async def save_decision(
        self,
        mention_text: str,
        candidate_entity_id: str | None,
        method: ResolutionMethod,
        score: float | None,
        status: ResolutionStatus,
        decided_by: str = "system:entity_resolver",
        details: dict | None = None,
        decision_id: str | None = None,
    ) -> ResolutionDecision:
        """Persists a resolution decision for auditability."""
        decision = ResolutionDecision(
            decision_id=decision_id or str(uuid.uuid4()),
            mention_text=mention_text,
            candidate_entity_id=candidate_entity_id,
            method=method,
            score=score,
            status=status,
            decided_by=decided_by,
            decided_at=datetime.now(UTC),
            details=details,
        )
        self.session.add(decision)
        await self.session.flush()
        return decision

    async def get_pending_aliases(self, limit: int = 100, offset: int = 0) -> Sequence[EntityAlias]:
        """Lists all entity aliases with PENDING status."""
        stmt = (
            select(EntityAlias)
            .where(EntityAlias.status == AliasStatus.PENDING)
            .order_by(EntityAlias.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def approve_alias(
        self, alias_id: str, decided_by: str = "human:reviewer"
    ) -> EntityAlias | None:
        """Approves a pending alias so future mention lookups auto-resolve immediately."""
        stmt = select(EntityAlias).where(EntityAlias.alias_id == alias_id)
        result = await self.session.execute(stmt)
        alias = result.scalar_one_or_none()
        if not alias:
            return None
        alias.status = AliasStatus.APPROVED
        await self.session.flush()
        return alias

    async def reject_alias(
        self, alias_id: str, decided_by: str = "human:reviewer"
    ) -> EntityAlias | None:
        """Rejects an alias."""
        stmt = select(EntityAlias).where(EntityAlias.alias_id == alias_id)
        result = await self.session.execute(stmt)
        alias = result.scalar_one_or_none()
        if not alias:
            return None
        alias.status = AliasStatus.REJECTED
        await self.session.flush()
        return alias

    async def merge_entities(
        self,
        source_entity_id: str,
        target_entity_id: str,
        decided_by: str = "human:reviewer",
    ) -> EntityMergeAudit:
        """Merges source_entity into target_entity with full reversibility audit trail.

        - Reassigns all aliases of source to target.
        - Updates candidate_fact foreign key pointers.
        - Records moved alias IDs in entity_merge_audit.
        - Sets source entity status to REJECTED.
        """
        source = await self.get_entity_by_id(source_entity_id)
        target = await self.get_entity_by_id(target_entity_id)
        if not source or not target:
            raise ValueError(f"Entities not found: {source_entity_id=}, {target_entity_id=}")

        # Collect alias IDs to move
        stmt_aliases = select(EntityAlias).where(EntityAlias.entity_id == source_entity_id)
        res_aliases = await self.session.execute(stmt_aliases)
        source_aliases = res_aliases.scalars().all()
        moved_ids = [a.alias_id for a in source_aliases]

        # Reassign aliases to target
        if moved_ids:
            await self.session.execute(
                update(EntityAlias)
                .where(EntityAlias.entity_id == source_entity_id)
                .values(entity_id=target_entity_id)
            )

        # Update candidate facts references
        await self.session.execute(
            update(CandidateFact)
            .where(CandidateFact.subject_entity_id == source_entity_id)
            .values(subject_entity_id=target_entity_id)
        )
        await self.session.execute(
            update(CandidateFact)
            .where(CandidateFact.object_entity_id == source_entity_id)
            .values(object_entity_id=target_entity_id)
        )

        # Mark source entity REJECTED (merged)
        source.status = EntityStatus.REJECTED

        # Record audit trail
        audit = EntityMergeAudit(
            merge_id=str(uuid.uuid4()),
            source_entity_id=source_entity_id,
            target_entity_id=target_entity_id,
            source_canonical_name=source.canonical_name,
            moved_alias_ids=moved_ids,
            decided_by=decided_by,
            decided_at=datetime.now(UTC),
        )
        self.session.add(audit)
        await self.session.flush()
        await self.session.refresh(target, ["aliases"])
        return audit

    async def seed_pilot_entities(
        self, manifest_path: Path | str | None = None
    ) -> list[Entity]:
        """Seeds canonical entities idempotently from the registry or manifest file."""
        import yaml

        pilots: list[dict[str, Any]] = []
        candidate_paths = [
            Path(manifest_path) if manifest_path else None,
            Path("data/registry/companies.yaml"),
            Path("data/corpus_manifest.yaml"),
        ]
        loaded_data = None
        for p in candidate_paths:
            if p and p.exists():
                try:
                    with open(p, encoding="utf-8") as f:
                        loaded_data = yaml.safe_load(f)
                    if loaded_data and "companies" in loaded_data:
                        break
                except Exception:
                    continue

        if loaded_data and "companies" in loaded_data:
            for item in loaded_data["companies"]:
                name = item.get("canonical_name") or item.get("name")
                if not name:
                    continue
                cin = item.get("cin")
                isin = item.get("isin")
                raw_aliases = item.get("aliases", [])
                aliases = list(dict.fromkeys([name] + raw_aliases))
                pilots.append(
                    {
                        "canonical_name": name,
                        "cin": cin,
                        "isin": isin,
                        "entity_type": EntityType.COMPANY,
                        "aliases": aliases,
                    }
                )

        seeded_entities: list[Entity] = []
        for p in pilots:
            ent = None
            if p["cin"]:
                ent = await self.get_entity_by_cin(p["cin"])  # type: ignore[arg-type]
            if not ent:
                ent = await self.get_entity_by_canonical_name(p["canonical_name"])  # type: ignore[arg-type]
            if not ent:
                ent = await self.create_entity(
                    canonical_name=p["canonical_name"],  # type: ignore[arg-type]
                    cin=p["cin"],  # type: ignore[arg-type]
                    isin=p["isin"],  # type: ignore[arg-type]
                    entity_type=p["entity_type"],  # type: ignore[arg-type]
                    status=EntityStatus.APPROVED,
                )
            # Query existing aliases explicitly
            stmt_aliases = select(EntityAlias.normalized_alias).where(
                EntityAlias.entity_id == ent.entity_id
            )
            res_aliases = await self.session.execute(stmt_aliases)
            existing_aliases = set(res_aliases.scalars().all())

            for alias_text in p["aliases"]:  # type: ignore[attr-defined]
                norm_alias = normalize_mention(alias_text).normalized_text
                if norm_alias not in existing_aliases:
                    await self.add_alias(
                        entity_id=ent.entity_id,
                        alias_text=alias_text,
                        status=AliasStatus.APPROVED,
                        source="REGISTRY",
                    )
                    existing_aliases.add(norm_alias)

            seeded_entities.append(ent)
        await self.session.commit()
        return seeded_entities
