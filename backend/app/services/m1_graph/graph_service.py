"""Graph domain service orchestrating Cytoscape subgraph retrieval and rebuilds."""

import logging
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import Entity, EntityType
from app.models.filings import Company
from app.models.graph import GraphProjectionMetadata
from app.models.validation import Fact, FactStatus
from app.schemas.graph import (
    GraphEdge,
    GraphEdgeData,
    GraphNode,
    GraphNodeData,
    GraphSubgraphResponse,
)
from app.services.m1_graph.constants import (
    CLOSED_GRAPH_RELATIONS,
    DEFAULT_GRAPH_HOPS,
    DEFAULT_GRAPH_LIMIT,
    TARGET_CORPUS_VERSION,
    TARGET_GRAPH_PROJECTION_VERSION,
    TARGET_SEARCH_INDEX_VERSION,
)
from app.services.m1_graph.graph_store import GraphStoreProtocol, get_graph_store
from app.services.m1_graph.outbox_worker import OutboxWorker

logger = logging.getLogger(__name__)


class GraphService:
    """Provides high-level graph operations, Cytoscape serialization, and rebuild logic."""

    def __init__(self, graph_store: GraphStoreProtocol | None = None) -> None:
        self.graph_store = graph_store or get_graph_store()
        self.outbox_worker = OutboxWorker(self.graph_store)

    async def check_staleness(self, session: AsyncSession) -> tuple[bool, list[dict[str, str]]]:
        """Check whether the graph projection is stale or lagging behind canonical SQL facts."""
        warnings: list[dict[str, str]] = []
        is_stale = False

        # 1. Check outbox lag
        lag = await self.outbox_worker.get_lag_metrics(session)
        if lag["pending_count"] > 0:
            is_stale = True
            warnings.append(
                {
                    "code": "GRAPH_PROJECTION_LAGGING",
                    "message": (
                        f"Graph projection has {lag['pending_count']} pending events "
                        f"(oldest age: {lag['oldest_age_seconds']:.1f}s)."
                    ),
                }
            )

        # 2. Check version alignment
        stmt = select(GraphProjectionMetadata).where(GraphProjectionMetadata.key == "current")
        res = await session.execute(stmt)
        meta = res.scalar_one_or_none()

        if meta:
            if meta.graph_projection_version != TARGET_GRAPH_PROJECTION_VERSION:
                is_stale = True
                warnings.append(
                    {
                        "code": "GRAPH_VERSION_MISMATCH",
                        "message": (
                            f"Graph projection version '{meta.graph_projection_version}' diverges "
                            f"from target '{TARGET_GRAPH_PROJECTION_VERSION}'."
                        ),
                    }
                )
            if meta.corpus_version != TARGET_CORPUS_VERSION:
                is_stale = True
                warnings.append(
                    {
                        "code": "CORPUS_VERSION_MISMATCH",
                        "message": (
                            f"Corpus version '{meta.corpus_version}' diverges "
                            f"from target '{TARGET_CORPUS_VERSION}'."
                        ),
                    }
                )
            if meta.search_index_version != TARGET_SEARCH_INDEX_VERSION:
                is_stale = True
                warnings.append(
                    {
                        "code": "INDEX_VERSION_MISMATCH",
                        "message": (
                            f"Search index version '{meta.search_index_version}' diverges "
                            f"from target '{TARGET_SEARCH_INDEX_VERSION}'."
                        ),
                    }
                )
        else:
            is_stale = True
            warnings.append(
                {
                    "code": "GRAPH_METADATA_MISSING",
                    "message": "Graph projection metadata has not been initialized.",
                }
            )

        return is_stale, warnings

    async def resolve_entity_id(self, session: AsyncSession, identifier: str) -> str | None:
        """Resolve entity UUID from entity_id, company_id, CIN, or canonical name."""
        # 1. Exact entity_id match
        ent_stmt = select(Entity.entity_id).where(Entity.entity_id == identifier)
        ent_res = await session.execute(ent_stmt)
        match = ent_res.scalar_one_or_none()
        if match:
            return match

        # 2. Company table ID match
        comp_stmt = select(Company).where(Company.company_id == identifier)
        comp_res = await session.execute(comp_stmt)
        company = comp_res.scalar_one_or_none()
        if company:
            # Match the company's entity: same CIN first, then same name; prefer COMPANY-type
            # entities (a bank can also exist as an ORG entity, e.g. as a lender to another company)
            if company.cin:
                cin_res = await session.execute(select(Entity.entity_id).where(Entity.cin == company.cin))
                e_id = cin_res.scalars().first()
                if e_id:
                    return e_id
            m_stmt = (
                select(Entity.entity_id)
                .where(Entity.canonical_name == company.canonical_name)
                .order_by((Entity.entity_type == EntityType.COMPANY).desc())
            )
            e_id = (await session.execute(m_stmt)).scalars().first()
            if e_id:
                return e_id

        # 3. Match by CIN or canonical name directly (first match, COMPANY-type preferred)
        direct_stmt = (
            select(Entity.entity_id)
            .where((Entity.cin == identifier) | (Entity.canonical_name.ilike(identifier)))
            .order_by((Entity.entity_type == EntityType.COMPANY).desc())
        )
        direct_res = await session.execute(direct_stmt)
        return direct_res.scalars().first()

    async def get_subgraph(
        self,
        session: AsyncSession,
        identifier: str,
        hops: int = DEFAULT_GRAPH_HOPS,
        allowed_relations: Sequence[str] | None = None,
        period: str | None = None,
        limit: int = DEFAULT_GRAPH_LIMIT,
    ) -> tuple[GraphSubgraphResponse, list[str], bool, list[dict[str, str]]]:
        """Fetch Cytoscape-compatible subgraph with evidence tracking and staleness signals."""
        entity_id = await self.resolve_entity_id(session, identifier)
        if not entity_id:
            # Return empty response if entity not found
            is_stale, warnings = await self.check_staleness(session)
            empty_resp = GraphSubgraphResponse(
                nodes=[],
                edges=[],
                truncated=False,
                node_count=0,
                edge_count=0,
                is_stale=is_stale,
            )
            return empty_resp, [], is_stale, warnings

        # Query graph projection
        raw_nodes, raw_edges, truncated = await self.graph_store.get_subgraph(
            entity_id=entity_id,
            hops=hops,
            allowed_relations=allowed_relations,
            period=period,
            limit=limit,
        )

        # Assemble Cytoscape nodes
        cy_nodes: list[GraphNode] = []
        for n in raw_nodes:
            cy_nodes.append(
                GraphNode(
                    data=GraphNodeData(
                        id=n["entity_id"],
                        label=n["canonical_name"],
                        entity_type=n.get("entity_type", "OTHER"),
                        cin=n.get("cin"),
                        isin=n.get("isin"),
                    )
                )
            )

        # Assemble Cytoscape edges and accumulate evidence IDs
        cy_edges: list[GraphEdge] = []
        all_evidence_ids: set[str] = set()

        for e in raw_edges:
            ev_list = e.get("evidence_ids") or []
            all_evidence_ids.update(ev_list)

            cy_edges.append(
                GraphEdge(
                    data=GraphEdgeData(
                        id=e["fact_id"],
                        source=e["subject_id"],
                        target=e["object_id"],
                        label=e["relation_type"],
                        relation_type=e["relation_type"],
                        value=e.get("value"),
                        unit=e.get("unit"),
                        period=e.get("period"),
                        basis=e.get("basis"),
                        evidence_ids=ev_list,
                        document_version_id=e.get("document_version_id"),
                    )
                )
            )

        is_stale, warnings = await self.check_staleness(session)

        response = GraphSubgraphResponse(
            nodes=cy_nodes,
            edges=cy_edges,
            truncated=truncated,
            node_count=len(cy_nodes),
            edge_count=len(cy_edges),
            is_stale=is_stale,
        )

        return response, sorted(all_evidence_ids), is_stale, warnings

    async def rebuild_from_sql(self, session: AsyncSession) -> tuple[int, int]:
        """Full rebuild: wipes projection and rebuilds from canonical SQL facts."""
        logger.info("Starting full rebuild of Neo4j graph projection from canonical SQL...")

        # 1. Wipe graph store and initialize schema constraints
        await self.graph_store.wipe_all()
        await self.graph_store.init_schema()

        # 2. Query all ACCEPTED relational facts
        stmt = (
            select(Fact)
            .options(selectinload(Fact.evidence_items))
            .where(
                Fact.status == FactStatus.ACCEPTED,
                Fact.subject_entity_id.isnot(None),
                Fact.object_entity_id.isnot(None),
            )
        )
        res = await session.execute(stmt)
        facts = res.scalars().all()

        # Collect entities to project
        entity_ids: set[str] = set()
        valid_facts: list[Fact] = []
        for f in facts:
            if f.relation_type.upper() in CLOSED_GRAPH_RELATIONS:
                valid_facts.append(f)
                if f.subject_entity_id:
                    entity_ids.add(f.subject_entity_id)
                if f.object_entity_id:
                    entity_ids.add(f.object_entity_id)

        # 3. Project entity nodes
        if entity_ids:
            ent_stmt = select(Entity).where(Entity.entity_id.in_(entity_ids))
            ent_res = await session.execute(ent_stmt)
            entities = ent_res.scalars().all()

            for ent in entities:
                await self.graph_store.upsert_node(
                    entity_id=ent.entity_id,
                    canonical_name=ent.canonical_name,
                    entity_type=ent.entity_type,
                    cin=ent.cin,
                    isin=ent.isin,
                )

        # 4. Project relationships
        for f in valid_facts:
            ev_ids = [e.evidence_id for e in f.evidence_items]
            val_float = float(f.value_numeric) if f.value_numeric is not None else None

            await self.graph_store.upsert_relationship(
                fact_id=f.fact_id,
                subject_id=f.subject_entity_id,  # type: ignore[arg-type]
                relation_type=f.relation_type.upper(),
                object_id=f.object_entity_id,  # type: ignore[arg-type]
                value=val_float,
                unit=f.unit,
                period=f.period,
                basis=f.basis,
                evidence_ids=ev_ids,
                document_version_id=f.version_id,
                status="ACCEPTED",
            )

        # 5. Update metadata
        node_count, edge_count = await self.graph_store.get_counts()
        meta_stmt = select(GraphProjectionMetadata).where(GraphProjectionMetadata.key == "current")
        meta_res = await session.execute(meta_stmt)
        meta = meta_res.scalar_one_or_none()

        now = datetime.now(UTC)
        if meta:
            meta.node_count = node_count
            meta.edge_count = edge_count
            meta.graph_projection_version = TARGET_GRAPH_PROJECTION_VERSION
            meta.corpus_version = TARGET_CORPUS_VERSION
            meta.search_index_version = TARGET_SEARCH_INDEX_VERSION
            meta.last_rebuilt_at = now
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
        logger.info(
            "Graph rebuild complete. Projected %d nodes and %d edges.",
            node_count,
            edge_count,
        )
        return node_count, edge_count
