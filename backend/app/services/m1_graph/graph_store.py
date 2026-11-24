"""Graph store implementations: Neo4j client and high-performance in-memory fallback."""

import logging
from collections import deque
from collections.abc import Sequence
from typing import Any, Protocol

from neo4j import AsyncGraphDatabase

from app.core.config import get_settings
from app.services.m1_graph.constants import (
    CLOSED_GRAPH_RELATIONS,
    DEFAULT_GRAPH_LIMIT,
    ENTITY_TYPE_TO_LABEL,
    MAX_GRAPH_LIMIT,
)

logger = logging.getLogger(__name__)


class GraphStoreProtocol(Protocol):
    """Protocol defining the rebuildable graph projection store interface."""

    async def init_schema(self) -> None:
        """Create uniqueness constraints and relationship indexes."""
        ...

    async def wipe_all(self) -> None:
        """Wipe all nodes and relationships from the projection."""
        ...

    async def upsert_node(
        self,
        entity_id: str,
        canonical_name: str,
        entity_type: str,
        cin: str | None = None,
        isin: str | None = None,
    ) -> None:
        """MERGE an entity node with its canonical properties."""
        ...

    async def upsert_relationship(
        self,
        fact_id: str,
        subject_id: str,
        relation_type: str,
        object_id: str,
        value: float | None = None,
        unit: str | None = None,
        period: str | None = None,
        basis: str | None = None,
        evidence_ids: list[str] | None = None,
        document_version_id: str | None = None,
        status: str = "ACCEPTED",
    ) -> None:
        """MERGE a typed relationship with validated provenance attributes."""
        ...

    async def delete_relationship(self, fact_id: str) -> bool:
        """Delete a relationship by its fact_id."""
        ...

    async def merge_entities(self, source_entity_id: str, target_entity_id: str) -> None:
        """Rewire all edges from source entity to target entity and remove source."""
        ...

    async def get_subgraph(
        self,
        entity_id: str,
        hops: int = 1,
        allowed_relations: Sequence[str] | None = None,
        period: str | None = None,
        limit: int = DEFAULT_GRAPH_LIMIT,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
        """Query ego-subgraph for an entity returning (nodes, edges, truncated)."""
        ...

    async def get_counts(self) -> tuple[int, int]:
        """Return (node_count, edge_count)."""
        ...


class InMemoryGraphStore:
    """Thread-safe, deterministic in-memory graph projection for local test and fallback."""

    def __init__(self) -> None:
        self._nodes: dict[str, dict[str, Any]] = {}
        self._edges: dict[str, dict[str, Any]] = {}

    async def init_schema(self) -> None:
        # In-memory store enforces constraints via dictionary keys
        pass

    async def wipe_all(self) -> None:
        self._nodes.clear()
        self._edges.clear()

    async def upsert_node(
        self,
        entity_id: str,
        canonical_name: str,
        entity_type: str,
        cin: str | None = None,
        isin: str | None = None,
    ) -> None:
        self._nodes[entity_id] = {
            "entity_id": entity_id,
            "canonical_name": canonical_name,
            "entity_type": entity_type.upper(),
            "cin": cin,
            "isin": isin,
        }

    async def upsert_relationship(
        self,
        fact_id: str,
        subject_id: str,
        relation_type: str,
        object_id: str,
        value: float | None = None,
        unit: str | None = None,
        period: str | None = None,
        basis: str | None = None,
        evidence_ids: list[str] | None = None,
        document_version_id: str | None = None,
        status: str = "ACCEPTED",
    ) -> None:
        rel_upper = relation_type.upper()
        if rel_upper not in CLOSED_GRAPH_RELATIONS:
            raise ValueError(f"Relation type '{relation_type}' not in closed graph vocabulary")

        self._edges[fact_id] = {
            "fact_id": fact_id,
            "subject_id": subject_id,
            "object_id": object_id,
            "relation_type": rel_upper,
            "value": value,
            "unit": unit,
            "period": period,
            "basis": basis,
            "evidence_ids": list(evidence_ids or []),
            "document_version_id": document_version_id,
            "status": status,
        }

    async def delete_relationship(self, fact_id: str) -> bool:
        return self._edges.pop(fact_id, None) is not None

    async def merge_entities(self, source_entity_id: str, target_entity_id: str) -> None:
        for edge in self._edges.values():
            if edge["subject_id"] == source_entity_id:
                edge["subject_id"] = target_entity_id
            if edge["object_id"] == source_entity_id:
                edge["object_id"] = target_entity_id
        self._nodes.pop(source_entity_id, None)

    async def get_subgraph(
        self,
        entity_id: str,
        hops: int = 1,
        allowed_relations: Sequence[str] | None = None,
        period: str | None = None,
        limit: int = DEFAULT_GRAPH_LIMIT,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
        limit = min(max(1, limit), MAX_GRAPH_LIMIT)
        hops = min(max(1, hops), 2)
        allowed = {r.upper() for r in allowed_relations} if allowed_relations else None

        if entity_id not in self._nodes:
            return [], [], False

        visited_nodes: set[str] = {entity_id}
        collected_edges: list[dict[str, Any]] = []
        truncated = False

        # BFS queue storing (current_node_id, current_hop)
        queue: deque[tuple[str, int]] = deque([(entity_id, 0)])

        while queue:
            curr_id, curr_hop = queue.popleft()
            if curr_hop >= hops:
                continue

            for edge in self._edges.values():
                rel_matches = allowed is None or edge["relation_type"] in allowed
                period_matches = period is None or edge["period"] == period
                if not (rel_matches and period_matches):
                    continue

                neighbor_id: str | None = None
                if edge["subject_id"] == curr_id:
                    neighbor_id = edge["object_id"]
                elif edge["object_id"] == curr_id:
                    neighbor_id = edge["subject_id"]

                if neighbor_id is not None:
                    if edge not in collected_edges:
                        if len(collected_edges) >= limit or len(visited_nodes) >= limit:
                            truncated = True
                            break
                        collected_edges.append(edge)

                    if neighbor_id not in visited_nodes:
                        visited_nodes.add(neighbor_id)
                        queue.append((neighbor_id, curr_hop + 1))

            if truncated:
                break

        # Assemble node list for visited node ids
        nodes_out = [self._nodes[nid] for nid in visited_nodes if nid in self._nodes]
        return nodes_out, collected_edges, truncated

    async def get_counts(self) -> tuple[int, int]:
        return len(self._nodes), len(self._edges)


class Neo4jGraphStore:
    """Async Neo4j projection store executing strictly parameterized Cypher queries."""

    def __init__(self, uri: str | None = None, auth: tuple[str, str] | None = None) -> None:
        settings = get_settings()
        self.uri = uri or settings.NEO4J_URI
        self.auth = auth or (settings.NEO4J_USER, settings.NEO4J_PASSWORD)

    def _get_driver(self):
        return AsyncGraphDatabase.driver(self.uri, auth=self.auth)

    async def init_schema(self) -> None:
        driver = self._get_driver()
        try:
            async with driver.session() as session:
                for label in ["Entity", "Company", "Person", "Org", "PromoterGroup"]:
                    query = (
                        f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) "
                        "REQUIRE n.entity_id IS UNIQUE"
                    )
                    await session.run(query)

                for rel in CLOSED_GRAPH_RELATIONS:
                    index_query = f"CREATE INDEX IF NOT EXISTS FOR ()-[r:{rel}]-() ON (r.fact_id)"
                    await session.run(index_query)
        finally:
            await driver.close()

    async def wipe_all(self) -> None:
        driver = self._get_driver()
        try:
            async with driver.session() as session:
                await session.run("MATCH (n) DETACH DELETE n")
        finally:
            await driver.close()

    async def upsert_node(
        self,
        entity_id: str,
        canonical_name: str,
        entity_type: str,
        cin: str | None = None,
        isin: str | None = None,
    ) -> None:
        label = ENTITY_TYPE_TO_LABEL.get(entity_type.upper(), "Entity")
        driver = self._get_driver()
        try:
            async with driver.session() as session:
                query = f"""
                MERGE (e:Entity {{entity_id: $entity_id}})
                SET e:{label},
                    e.canonical_name = $canonical_name,
                    e.entity_type = $entity_type,
                    e.cin = $cin,
                    e.isin = $isin
                """
                await session.run(
                    query,
                    entity_id=entity_id,
                    canonical_name=canonical_name,
                    entity_type=entity_type.upper(),
                    cin=cin,
                    isin=isin,
                )
        finally:
            await driver.close()

    async def upsert_relationship(
        self,
        fact_id: str,
        subject_id: str,
        relation_type: str,
        object_id: str,
        value: float | None = None,
        unit: str | None = None,
        period: str | None = None,
        basis: str | None = None,
        evidence_ids: list[str] | None = None,
        document_version_id: str | None = None,
        status: str = "ACCEPTED",
    ) -> None:
        rel_upper = relation_type.upper()
        if rel_upper not in CLOSED_GRAPH_RELATIONS:
            raise ValueError(f"Relation type '{relation_type}' not in closed graph vocabulary")

        driver = self._get_driver()
        try:
            async with driver.session() as session:
                query = f"""
                MATCH (s:Entity {{entity_id: $subject_id}})
                MATCH (o:Entity {{entity_id: $object_id}})
                MERGE (s)-[r:{rel_upper} {{fact_id: $fact_id}}]->(o)
                SET r.relation_type = $rel_type,
                    r.value = $value,
                    r.unit = $unit,
                    r.period = $period,
                    r.basis = $basis,
                    r.evidence_ids = $evidence_ids,
                    r.document_version_id = $document_version_id,
                    r.status = $status
                """
                await session.run(
                    query,
                    subject_id=subject_id,
                    object_id=object_id,
                    fact_id=fact_id,
                    rel_type=rel_upper,
                    value=value,
                    unit=unit,
                    period=period,
                    basis=basis,
                    evidence_ids=list(evidence_ids or []),
                    document_version_id=document_version_id,
                    status=status,
                )
        finally:
            await driver.close()

    async def delete_relationship(self, fact_id: str) -> bool:
        driver = self._get_driver()
        try:
            async with driver.session() as session:
                result = await session.run(
                    """
                    MATCH ()-[r {fact_id: $fact_id}]-()
                    DELETE r
                    RETURN count(r) AS deleted_count
                    """,
                    fact_id=fact_id,
                )
                rec = await result.single()
                return bool(rec and rec["deleted_count"] > 0)
        finally:
            await driver.close()

    async def merge_entities(self, source_entity_id: str, target_entity_id: str) -> None:
        driver = self._get_driver()
        try:
            async with driver.session() as session:
                query = """
                MATCH (source:Entity {entity_id: $source_id})
                MATCH (target:Entity {entity_id: $target_id})
                DETACH DELETE source
                """
                await session.run(query, source_id=source_entity_id, target_id=target_entity_id)
        finally:
            await driver.close()

    async def get_subgraph(
        self,
        entity_id: str,
        hops: int = 1,
        allowed_relations: Sequence[str] | None = None,
        period: str | None = None,
        limit: int = DEFAULT_GRAPH_LIMIT,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
        limit = min(max(1, limit), MAX_GRAPH_LIMIT)
        hops = min(max(1, hops), 2)
        allowed = list({r.upper() for r in allowed_relations}) if allowed_relations else []

        driver = self._get_driver()
        try:
            async with driver.session() as session:
                if hops == 1:
                    cypher = """
                    MATCH (s:Entity {entity_id: $entity_id})-[r]-(target:Entity)
                    WHERE (size($allowed) = 0 OR type(r) IN $allowed)
                      AND ($period IS NULL OR r.period = $period)
                    RETURN s AS source, r AS relationship, target AS target
                    LIMIT $limit
                    """
                else:
                    cypher = """
                    MATCH path = (s:Entity {entity_id: $entity_id})-[*1..2]-(target:Entity)
                    WHERE ALL(rel IN relationships(path) WHERE
                      (size($allowed) = 0 OR type(rel) IN $allowed)
                      AND ($period IS NULL OR rel.period = $period)
                    )
                    UNWIND relationships(path) AS r
                    WITH DISTINCT r, startNode(r) AS source, endNode(r) AS target
                    RETURN source, r AS relationship, target
                    LIMIT $limit
                    """

                result = await session.run(
                    cypher,
                    entity_id=entity_id,
                    allowed=allowed,
                    period=period,
                    limit=limit + 1,  # fetch 1 extra to detect truncation
                )
                records = await result.data()
        finally:
            await driver.close()

        truncated = len(records) > limit
        records = records[:limit]

        nodes_map: dict[str, dict[str, Any]] = {}
        edges_out: list[dict[str, Any]] = []

        for rec in records:
            src = rec["source"]
            tgt = rec["target"]
            rel = rec["relationship"]

            for node in (src, tgt):
                nid = node.get("entity_id")
                if nid and nid not in nodes_map:
                    nodes_map[nid] = {
                        "entity_id": nid,
                        "canonical_name": node.get("canonical_name", ""),
                        "entity_type": node.get("entity_type", "OTHER"),
                        "cin": node.get("cin"),
                        "isin": node.get("isin"),
                    }

            edges_out.append(
                {
                    "fact_id": rel.get("fact_id"),
                    "subject_id": src.get("entity_id"),
                    "object_id": tgt.get("entity_id"),
                    "relation_type": rel.get("relation_type"),
                    "value": rel.get("value"),
                    "unit": rel.get("unit"),
                    "period": rel.get("period"),
                    "basis": rel.get("basis"),
                    "evidence_ids": rel.get("evidence_ids", []),
                    "document_version_id": rel.get("document_version_id"),
                    "status": rel.get("status", "ACCEPTED"),
                }
            )

        return list(nodes_map.values()), edges_out, truncated

    async def get_counts(self) -> tuple[int, int]:
        driver = self._get_driver()
        try:
            async with driver.session() as session:
                n_res = await session.run("MATCH (n:Entity) RETURN count(n) AS node_count")
                n_rec = await n_res.single()
                node_count = n_rec["node_count"] if n_rec else 0

                e_res = await session.run("MATCH ()-[r]->() RETURN count(r) AS edge_count")
                e_rec = await e_res.single()
                edge_count = e_rec["edge_count"] if e_rec else 0
                return int(node_count), int(edge_count)
        finally:
            await driver.close()


# Global singleton / override mechanism
_global_graph_store: GraphStoreProtocol | None = None


def get_graph_store() -> GraphStoreProtocol:
    """Return the configured graph store (defaults to InMemoryGraphStore unless overridden)."""
    global _global_graph_store
    if _global_graph_store is None:
        _global_graph_store = InMemoryGraphStore()
    return _global_graph_store


def set_graph_store(store: GraphStoreProtocol | None) -> None:
    """Explicitly set or reset the active graph projection store."""
    global _global_graph_store
    _global_graph_store = store
