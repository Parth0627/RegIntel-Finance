from typing import Literal

from pydantic import BaseModel, Field

from app.models.indexing import ChunkType


class ChunkSearchHit(BaseModel):
    """Debug search result item representing a retrieved chunk."""

    chunk_id: str
    chunk_type: ChunkType
    page_start: int
    page_end: int
    section_path: str
    text: str
    score: float
    token_count: int
    source_block_ids: list[str] = Field(default_factory=list)
    source_table_id: str | None = None
    company_id: str
    version_id: str


class SearchDebugResponse(BaseModel):
    """Debug search response containing retrieved chunks and retrieval metadata."""

    query: str
    mode: Literal["lexical", "dense", "hybrid"]
    total_hits: int
    hits: list[ChunkSearchHit] = Field(default_factory=list)


class IndexJobResponse(BaseModel):
    """Enqueue response for a document indexing task."""

    job_id: str
    version_id: str
    status: str = "PENDING"
    message: str = "Document indexing task enqueued"
