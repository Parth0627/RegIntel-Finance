from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class CoveredFilingItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str = Field(..., description="Document identifier")
    version_id: str = Field(..., description="Document version identifier")
    filing_type: str = Field(..., description="Filing type (e.g., DRHP, RHP, ANNUAL_REPORT)")
    title: str = Field(..., description="Filing title")
    version_label: str = Field(..., description="Version label (e.g., v1)")
    status: str = Field(..., description="Processing status")
    storage_ref: str = Field(..., description="Storage reference path")


class CompanySearchItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    company_id: str = Field(..., description="Company identifier")
    canonical_name: str = Field(..., description="Canonical legal corporate name")
    cin: str | None = Field(None, description="Corporate Identification Number (CIN)")
    isin: str | None = Field(
        None, description="International Securities Identification Number (ISIN)"
    )
    sector: str | None = Field(None, description="Industry sector")
    sector_group: str | None = Field(None, description="Standardized industry sector group")
    coverage_state: str = Field(
        default="NOT_INGESTED",
        description="Coverage status: VERIFIED, AUTO_EXTRACTED, INGESTING, NOT_INGESTED",
    )
    filing_count: int = Field(default=0, description="Total registered filings")
    accepted_fact_count: int = Field(default=0, description="Count of accepted facts")
    edge_count: int = Field(default=0, description="Count of knowledge graph edges")
    last_updated: str | None = Field(None, description="ISO timestamp of last update")
    aliases: list[str] = Field(default_factory=list, description="Approved corporate aliases")
    covered_filings: list[CoveredFilingItem] = Field(
        default_factory=list,
        description="Regulatory filings registered and covered for this company",
    )


class CompanySearchResponse(BaseModel):
    total_count: int = Field(..., description="Total matching companies")
    companies: list[CompanySearchItem] = Field(
        default_factory=list, description="List of matched companies"
    )


class CompanyCoverageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    company_id: str = Field(..., description="Company identifier")
    canonical_name: str = Field(..., description="Canonical company name")
    cin: str | None = Field(None, description="CIN")
    isin: str | None = Field(None, description="ISIN")
    sector: str | None = Field(None, description="Sector")
    sector_group: str | None = Field(None, description="Sector group")
    coverage_state: str = Field(
        ...,
        description="Coverage state: VERIFIED, AUTO_EXTRACTED, INGESTING, or NOT_INGESTED",
    )
    filing_count: int = Field(default=0, description="Count of filings")
    accepted_fact_count: int = Field(default=0, description="Count of accepted facts")
    edge_count: int = Field(default=0, description="Count of graph edges")
    human_reviewed_fact_count: int = Field(
        default=0, description="Count of human-reviewed accepted facts"
    )
    last_updated: str | None = Field(None, description="ISO timestamp of last pipeline activity")
    verification_date: str | None = Field(
        None, description="ISO timestamp when verification completed"
    )


class IngestionRequestCreate(BaseModel):
    company_id: str = Field(..., description="Company ID requesting ingestion for")
    notes: str | None = Field(None, description="Optional user notes or filing link")
    requested_by: str = Field(default="user", description="Identifier of requester")


class IngestionRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    request_id: str = Field(..., description="Request identifier")
    company_id: str = Field(..., description="Company identifier")
    canonical_name: str = Field(..., description="Company name")
    cin: str | None = Field(None, description="Company CIN")
    requested_by: str = Field(..., description="Requester")
    notes: str | None = Field(None, description="Notes")
    status: str = Field(..., description="Status (PENDING, FULFILLED, REJECTED)")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Update timestamp")


class AdminCompanyCoverageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    company_id: str
    canonical_name: str
    # False for companies hidden from customer pages (outside the 33-company demo set)
    is_active: bool = True
    sector_group: str | None = None
    cin: str | None = None
    isin: str | None = None
    coverage_state: str
    pipeline_stage: str
    filings_count: int
    candidates_count: int
    candidate_count: int | None = None
    accepted_facts_count: int
    accepted_count: int | None = None
    needs_review_count: int
    rejected_count: int
    edges_count: int
    last_updated: str | None = None


class AdminCoverageResponse(BaseModel):
    total_companies: int
    companies: list[AdminCompanyCoverageItem]
    ingestion_requests: list[IngestionRequestResponse]
