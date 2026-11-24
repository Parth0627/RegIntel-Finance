from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SourceSummaryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str | None = Field(None, description="Document identifier")
    document_title: str | None = Field(None, description="Document title")
    filing_type: str | None = Field(None, description="Filing type (e.g. DRHP)")
    version_id: str = Field(..., description="Document version identifier")
    version_label: str | None = Field(None, description="Version label (e.g. v1)")
    page: int | None = Field(None, description="Source page number where fact was evidenced")


class FactItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    fact_id: str = Field(..., description="Fact identifier")
    subject: str = Field(..., description="Subject canonical entity name or mention")
    subject_entity_id: str | None = Field(None, description="Subject entity UUID")
    subject_mention: str | None = Field(
        None, description="Original subject mention text in evidence"
    )
    relation: str = Field(..., description="Relation type or standardized financial metric name")
    object: str | None = Field(None, description="Object canonical entity name, mention, or None")
    object_entity_id: str | None = Field(None, description="Object entity UUID")
    object_mention: str | None = Field(None, description="Original object mention text in evidence")
    value_numeric: Decimal | None = Field(
        None, description="Exact numeric metric or ownership percentage"
    )
    unit: str | None = Field(None, description="Standardized unit (e.g. INR Crore, %)")
    period: str | None = Field(
        None, description="Applicable fiscal or reporting period (e.g. FY2024)"
    )
    basis: str | None = Field(None, description="Reporting basis (consolidated / standalone)")
    status: str = Field(..., description="Fact validation status (ACCEPTED, NEEDS_REVIEW, etc.)")
    evidence_ids: list[str] = Field(
        default_factory=list, description="IDs of supporting evidence spans"
    )
    source_summary: SourceSummaryItem = Field(
        ..., description="Summary of the source document and page"
    )
    conflict: bool = Field(
        False, description="Flag indicating conflicting values exist across versions"
    )
    superseded_by: str | None = Field(None, description="Fact ID that supersedes this fact, if any")
    created_at: datetime = Field(..., description="Creation timestamp")


class CompanyFactsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    company_id: str = Field(..., description="Target company identifier")
    canonical_name: str = Field(..., description="Target company canonical name")
    total_count: int = Field(..., description="Total count of facts matching the query")
    page: int = Field(1, description="Current page number (1-based)")
    size: int = Field(50, description="Items per page")
    facts: list[FactItemResponse] = Field(
        default_factory=list, description="List of validated facts"
    )


class EvidenceDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    evidence_id: str = Field(..., description="Evidence identifier")
    doc_id: str = Field(..., description="Document identifier")
    version_id: str = Field(..., description="Document version identifier")
    document_title: str | None = Field(None, description="Title of the source filing")
    version_label: str | None = Field(None, description="Version label")
    page: int = Field(..., description="1-based page number in the source filing")
    bbox: dict[str, Any] | None = Field(None, description="Bounding box coordinates on the page")
    quote: str = Field(..., description="Verbatim text quote from the document")
    section_path: str | None = Field(
        None, description="Breadcrumb section path in filing hierarchy"
    )
    table_id: str | None = Field(
        None, description="Table identifier if quote originates in a table"
    )
    cell_ref: str | None = Field(None, description="Cell reference if quote originates in a table")
    pdf_url: str = Field(..., description="Authorized application URL to fetch the source PDF page")
    page_image_url: str | None = Field(None, description="URL to preview the rendered page image")
