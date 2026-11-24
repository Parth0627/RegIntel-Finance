from datetime import datetime

from pydantic import BaseModel, Field

from app.models.filings import DocumentVersionStatus, FilingType


class FilingRegistrationJSON(BaseModel):
    """Payload for registering a filing via local file path or seeding."""

    company_name: str = Field(min_length=1, max_length=255)
    cin: str | None = Field(default=None, max_length=21)
    isin: str | None = Field(default=None, max_length=12)
    sector: str = Field(default="Renewable Energy", max_length=100)
    filing_type: FilingType
    title: str = Field(min_length=1, max_length=255)
    source_url: str = Field(min_length=1, max_length=1024)
    file_path: str = Field(description="Local file path on server or workspace")
    supersedes_version_id: str | None = None
    version_label: str = Field(default="v1", max_length=100)


class DocumentVersionSummary(BaseModel):
    """Detailed summary of an immutable document version."""

    version_id: str
    document_id: str
    company_id: str
    company_name: str
    cin: str | None
    filing_type: str
    title: str
    source_url: str
    version_label: str
    sha256: str
    storage_ref: str
    byte_size: int
    page_count: int | None
    status: DocumentVersionStatus
    supersedes_version_id: str | None
    ingested_at: datetime


class FilingChainResponse(BaseModel):
    """Version detail with its complete supersedes lineage chain ordered oldest to newest."""

    version: DocumentVersionSummary
    chain: list[DocumentVersionSummary]
