"""Outbox worker consuming transactional outbox events to maintain the Neo4j graph projection."""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import Entity
from app.models.graph import GraphProjectionMetadata, OutboxDeadLetter
from app.models.validation import Fact, FactStatus, OutboxEvent, OutboxStatus
from app.services.m1_graph.constants import (
    CLOSED_GRAPH_RELATIONS,
    TARGET_CORPUS_VERSION,
    TARGET_GRAPH_PROJECTION_VERSION,
    TARGET_SEARCH_INDEX_VERSION,
)
from app.services.m1_graph.graph_store import GraphStoreProtocol, get_graph_store

logger = logging.getLogger(__name__)

MAX_RETRIES: int = 3


class OutboxWorker:
    """Processes outbox events and updates the rebuildable graph projection."""

    def __init__(self, graph_store: GraphStoreProtocol | None = None) -> None:
        self.graph_store = graph_store or get_graph_store()

    async def get_lag_metrics(self, session: AsyncSession) -> dict[str, Any]:
        """Compute lag metrics: count of pending events and age of the oldest event."""
        count_stmt = select(func.count(OutboxEvent.event_id)).where(
            OutboxEvent.status == OutboxStatus.PENDING
        )
        count_res = await session.execute(count_stmt)
        pending_count = count_res.scalar() or 0

        oldest_stmt = (
            select(OutboxEvent.created_at)
            .where(OutboxEvent.status == OutboxStatus.PENDING)
            .order_by(OutboxEvent.created_at.asc())
            .limit(1)
        )
        oldest_res = await session.execute(oldest_stmt)
        oldest_created = oldest_res.scalar_one_or_none()

        oldest_age_seconds = 0.0
        if oldest_created:
            now = datetime.now(UTC)
            # Ensure timezone-aware subtraction
            if oldest_created.tzinfo is None:
                oldest_created = oldest_created.replace(tzinfo=UTC)
            oldest_age_seconds = max(0.0, (now - oldest_created).total_seconds())

        return {
            "pending_count": pending_count,
            "oldest_age_seconds": oldest_age_seconds,
        }

    async def process_event(self, session: AsyncSession, event: OutboxEvent) -> bool:
        """Process a single outbox event with idempotent graph operations and retry/dead-letter."""
        try:
            event_type = event.event_type.upper()
            payload = event.payload or {}

            if event_type == "FACT_ACCEPTED":
                await self._handle_fact_accepted(session, payload)
            elif event_type in ("FACT_REVOKED", "FACT_REJECTED"):
                await self._handle_fact_revoked(payload)
            elif event_type == "ENTITY_MERGED":
                await self._handle_entity_merged(payload)
            elif event_type == "ALIAS_CHANGED":
                await self._handle_alias_changed(session, payload)
            else:
                logger.info("Ignoring unhandled outbox event type: %s", event_type)

            event.status = OutboxStatus.PROCESSED
            event.processed_at = datetime.now(UTC)
            event.last_error = None
            return True

        except Exception as exc:
            logger.exception("Error processing outbox event %s: %s", event.event_id, exc)
            event.retry_count += 1
            event.last_error = str(exc)

            if event.retry_count >= MAX_RETRIES:
                event.status = OutboxStatus.FAILED
                dead_letter = OutboxDeadLetter(
                    dead_letter_id=str(uuid.uuid4()),
                    event_id=event.event_id,
                    event_type=event.event_type,
                    payload=event.payload,
                    error_message=str(exc),
                    retry_count=event.retry_count,
                    failed_at=datetime.now(UTC),
                )
                session.add(dead_letter)

            return False

    async def _handle_fact_accepted(self, session: AsyncSession, payload: dict[str, Any]) -> None:
        fact_id = payload.get("fact_id")
        if not fact_id:
            return

        stmt = (
            select(Fact).options(selectinload(Fact.evidence_items)).where(Fact.fact_id == fact_id)
        )
        fact_res = await session.execute(stmt)
        fact = fact_res.scalar_one_or_none()

        if not fact or fact.status != FactStatus.ACCEPTED:
            return

        # Quantitative or unary facts without object entities do not project relational edges
        if not (fact.subject_entity_id and fact.object_entity_id):
            return

        rel_upper = fact.relation_type.upper()
        if rel_upper not in CLOSED_GRAPH_RELATIONS:
            return

        # Fetch subject and object entities
        sub_stmt = select(Entity).where(Entity.entity_id == fact.subject_entity_id)
        sub_res = await session.execute(sub_stmt)
        sub_entity = sub_res.scalar_one_or_none()

        obj_stmt = select(Entity).where(Entity.entity_id == fact.object_entity_id)
        obj_res = await session.execute(obj_stmt)
        obj_entity = obj_res.scalar_one_or_none()

        if not (sub_entity and obj_entity):
            return

        # Upsert nodes
        await self.graph_store.upsert_node(
            entity_id=sub_entity.entity_id,
            canonical_name=sub_entity.canonical_name,
            entity_type=sub_entity.entity_type,
            cin=sub_entity.cin,
            isin=sub_entity.isin,
        )
        await self.graph_store.upsert_node(
            entity_id=obj_entity.entity_id,
            canonical_name=obj_entity.canonical_name,
            entity_type=obj_entity.entity_type,
            cin=obj_entity.cin,
            isin=obj_entity.isin,
        )

        evidence_ids = [e.evidence_id for e in fact.evidence_items]
        val_float = float(fact.value_numeric) if fact.value_numeric is not None else None

        # Upsert relationship
        await self.graph_store.upsert_relationship(
            fact_id=fact.fact_id,
            subject_id=fact.subject_entity_id,
            relation_type=rel_upper,
            object_id=fact.object_entity_id,
            value=val_float,
            unit=fact.unit,
            period=fact.period,
            basis=fact.basis,
            evidence_ids=evidence_ids,
            document_version_id=fact.version_id,
            status="ACCEPTED",
        )

    async def _handle_fact_revoked(self, payload: dict[str, Any]) -> None:
        fact_id = payload.get("fact_id")
        if fact_id:
            await self.graph_store.delete_relationship(fact_id)

    async def _handle_entity_merged(self, payload: dict[str, Any]) -> None:
        src = payload.get("source_entity_id")
        tgt = payload.get("target_entity_id")
        if src and tgt:
            await self.graph_store.merge_entities(src, tgt)

    async def _handle_alias_changed(self, session: AsyncSession, payload: dict[str, Any]) -> None:
        entity_id = payload.get("entity_id")
        if not entity_id:
            return
        stmt = select(Entity).where(Entity.entity_id == entity_id)
        res = await session.execute(stmt)
        ent = res.scalar_one_or_none()
        if ent:
            await self.graph_store.upsert_node(
                entity_id=ent.entity_id,
                canonical_name=ent.canonical_name,
                entity_type=ent.entity_type,
                cin=ent.cin,
                isin=ent.isin,
            )

    async def run_pending(self, session: AsyncSession, batch_size: int = 50) -> int:
        """Process a batch of pending events and update projection metadata."""
        stmt = (
            select(OutboxEvent)
            .where(OutboxEvent.status == OutboxStatus.PENDING)
            .order_by(OutboxEvent.created_at.asc())
            .limit(batch_size)
        )
        res = await session.execute(stmt)
        events = res.scalars().all()

        processed_count = 0
        for ev in events:
            ok = await self.process_event(session, ev)
            if ok:
                processed_count += 1

        await session.commit()
        await self.update_metadata(session)
        return processed_count

    async def update_metadata(self, session: AsyncSession) -> None:
        """Update node/edge count and timestamp in graph_projection_metadata table."""
        node_count, edge_count = await self.graph_store.get_counts()
        stmt = select(GraphProjectionMetadata).where(GraphProjectionMetadata.key == "current")
        res = await session.execute(stmt)
        meta = res.scalar_one_or_none()

        now = datetime.now(UTC)
        if meta:
            meta.node_count = node_count
            meta.edge_count = edge_count
            meta.graph_projection_version = TARGET_GRAPH_PROJECTION_VERSION
            meta.corpus_version = TARGET_CORPUS_VERSION
            meta.search_index_version = TARGET_SEARCH_INDEX_VERSION
            meta.updated_at = now
        else:
            meta = GraphProjectionMetadata(
                key="current",
                graph_projection_version=TARGET_GRAPH_PROJECTION_VERSION,
                corpus_version=TARGET_CORPUS_VERSION,
                search_index_version=TARGET_SEARCH_INDEX_VERSION,
                node_count=node_count,
                edge_count=edge_count,
                last_rebuilt_at=now,
                updated_at=now,
            )
            session.add(meta)

        await session.commit()
