from typing import Any

from pydantic import BaseModel, Field

from app.models.parsing import BlockType


class ParseJobResponse(BaseModel):
    """Enqueue response for a document parsing job."""

    job_id: str
    version_id: str
    status: str = "PENDING"
    message: str = "Document parsing job enqueued"


class JobStatusResponse(BaseModel):
    """Status and progress of an asynchronous Celery task."""

    job_id: str
    status: str
    progress: dict[str, Any] | None = None
    result: dict[str, Any] | None = None
    error: str | None = None


class BlockResponse(BaseModel):
    """Structured text block with coordinates and section breadcrumb."""

    block_id: str
    page_id: str
    block_type: BlockType
    reading_order: int
    text: str
    bbox: list[float]  # [x0, y0, x1, y1]
    section_path: str


class PageResponse(BaseModel):
    """A page of an ingested filing with blocks and OCR metadata."""

    page_id: str
    version_id: str
    page_number: int
    width: float
    height: float
    ocr_used: bool
    ocr_confidence: float | None = None
    text_quality_flag: str | None = None
    blocks: list[BlockResponse] = Field(default_factory=list)


class TableCellResponse(BaseModel):
    """An individual cell within a structured table."""

    cell_id: str
    table_id: str
    row_idx: int
    col_idx: int
    rowspan: int
    colspan: int
    text: str
    is_header: bool
    bbox: list[float] | None = None


class TableResponse(BaseModel):
    """A structured table representation with cells and grid preview."""

    table_id: str
    version_id: str
    page_id: str
    caption: str | None = None
    bbox: list[float]
    header_rows: int
    section_path: str
    part_index: int = 0
    parent_table_id: str | None = None
    cells: list[TableCellResponse] = Field(default_factory=list)
    grid: list[list[str]] = Field(default_factory=list)
