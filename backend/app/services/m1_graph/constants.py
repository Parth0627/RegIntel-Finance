"""Constants and closed vocabularies for Neo4j Graph Projection."""

CLOSED_GRAPH_RELATIONS: frozenset[str] = frozenset(
    {
        "OWNS",
        "PROMOTER_OF",
        "SUBSIDIARY_OF",
        "SUPPLIES_TO",
        "AUDITS",
        "LENDS_TO",
        # Key management, from the signature block of the audited financial statements
        "CEO_OF",
        "CFO_OF",
        "COMPANY_SECRETARY_OF",
    }
)

ENTITY_TYPE_TO_LABEL: dict[str, str] = {
    "COMPANY": "Company",
    "PERSON": "Person",
    "ORG": "Org",
    "PROMOTER_GROUP": "PromoterGroup",
}

DEFAULT_GRAPH_HOPS: int = 1
MAX_GRAPH_HOPS: int = 2
DEFAULT_GRAPH_LIMIT: int = 100
MAX_GRAPH_LIMIT: int = 150

TARGET_GRAPH_PROJECTION_VERSION: str = "v1.0"
TARGET_CORPUS_VERSION: str = "v1.0-pilot"
TARGET_SEARCH_INDEX_VERSION: str = "v1.0"
