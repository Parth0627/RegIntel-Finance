"""Cytoscape-friendly graph schemas conforming to Part A6 shared envelope."""

from pydantic import BaseModel, Field


class GraphNodeData(BaseModel):
    id: str = Field(..., description="Unique entity UUID")
    label: str = Field(..., description="Canonical entity display name")
    entity_type: str = Field(..., description="Entity classification (COMPANY, PERSON, ORG, etc.)")
    cin: str | None = Field(default=None, description="Corporate Identification Number if company")
    isin: str | None = Field(default=None, description="ISIN security code if company")


class GraphNode(BaseModel):
    data: GraphNodeData = Field(..., description="Cytoscape node payload")


class GraphEdgeData(BaseModel):
    id: str = Field(..., description="Unique fact UUID")
    source: str = Field(..., description="Subject entity UUID")
    target: str = Field(..., description="Object entity UUID")
    label: str = Field(..., description="Relationship type label")
    relation_type: str = Field(..., description="Closed relation type")
    value: float | None = Field(default=None, description="Numeric magnitude if applicable")
    unit: str | None = Field(default=None, description="Measurement unit if applicable")
    period: str | None = Field(default=None, description="Fiscal period or year")
    basis: str | None = Field(default=None, description="Consolidated or Standalone basis")
    evidence_ids: list[str] = Field(default_factory=list, description="Supporting evidence IDs")
    document_version_id: str | None = Field(default=None, description="Source document version ID")


class GraphEdge(BaseModel):
    data: GraphEdgeData = Field(..., description="Cytoscape edge payload")


class GraphSubgraphResponse(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list, description="Graph nodes in neighborhood")
    edges: list[GraphEdge] = Field(default_factory=list, description="Graph edges in neighborhood")
    truncated: bool = Field(default=False, description="True if query reached the node/edge cap")
    node_count: int = Field(default=0, description="Total nodes in subgraph")
    edge_count: int = Field(default=0, description="Total edges in subgraph")
    is_stale: bool = Field(default=False, description="True if projection lags behind SQL facts")
