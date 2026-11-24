"""RegIntel Finance - Module 3 Glossary Schemas.

Pydantic models for:
- Validating data/glossary/terms.yaml on load
- REST API request and response serialization
- Search scoring and formula enrichment
"""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field, field_validator

from app.models.glossary import GlossaryCategory, GlossaryDifficulty, GlossaryStatus
from app.services.market.formula_registry import FormulaDefinition


class SourceRef(BaseModel):
    """Citation reference pointing to SEBI regulations, Companies Act, or filing evidence."""

    source_type: str = Field(..., description="STATUTORY_ACT, SEBI_REGULATION, or FILING_EVIDENCE")
    citation: str = Field(..., description="Standard statutory section or regulation clause")
    evidence_id: str | None = Field(default=None, description="Filing evidence ID if defined directly in offer document")
    document_title: str | None = Field(default=None, description="Document title or statutory act name")
    page: int | None = Field(default=None, description="Page number if applicable")
    url: str | None = Field(default=None, description="Official public URL or SEBI gazette link")


class GlossaryTermYamlItem(BaseModel):
    """Schema for individual term definitions authored in terms.yaml."""

    term_id: str = Field(..., pattern=r"^[a-z0-9_-]+$", description="Lowercase slug identifier")
    canonical_term: str = Field(..., min_length=2, max_length=128, description="Standard financial term name")
    aliases: list[str] = Field(default_factory=list, description="Common variations, abbreviations, or acronyms")
    category: GlossaryCategory = Field(..., description="Financial categorization")
    difficulty: GlossaryDifficulty = Field(..., description="Target learner complexity level")
    definition_text: str = Field(..., min_length=20, description="Clear, plain-language educational definition")
    formula_id: str | None = Field(default=None, description="Foreign ID pointing to M2 Formula Registry")
    metric_id: str | None = Field(default=None, description="Linked quantitative metric in MetricRegistry")
    status: GlossaryStatus = Field(default=GlossaryStatus.DRAFT, description="Approval status (DRAFT or APPROVED)")
    plain_meaning: str | None = Field(default=None, description="2 to 3 simple sentences explaining the term")
    why_it_matters: str | None = Field(default=None, description="How it is used in the stock market in general terms")
    how_to_read: str | None = Field(default=None, description="Neutral interpretation of higher or lower values")
    simple_analogy: str | None = Field(default=None, description="One-sentence pedagogical analogy")
    common_misconceptions: list[str] = Field(default_factory=list, description="Common misconceptions to clarify")
    limitations: str | None = Field(default=None, description="What the metric or concept cannot tell you")
    related_term_ids: list[str] = Field(default_factory=list, description="Linked related term IDs")
    history_note: str | None = Field(default=None, description="Well-established background history if supported by sources")
    example_metric_id: str | None = Field(default=None, description="Linked M2 metric ID or M1 fact type")
    source_refs: list[SourceRef] = Field(default_factory=list, description="Authoritative citations or filing evidence IDs")
    reviewed_by: str | None = Field(default=None, description="Reviewer name or identifier who approved the term")
    example_text: str | None = Field(default=None, description="Realistic Indian capital markets example (e.g. Waaree, Premier)")
    audit_log: list[dict[str, Any]] = Field(default_factory=list, description="Audit trail entries")

    @field_validator("aliases")
    @classmethod
    def clean_aliases(cls, v: list[str]) -> list[str]:
        return [a.strip() for a in v if a and a.strip()]


class GlossaryTermsYamlFile(BaseModel):
    """Root container model for data/glossary/terms.yaml."""

    schema_version: str = Field(default="1.0.0")
    terms: list[GlossaryTermYamlItem] = Field(..., min_length=30, max_length=150)


class GlossaryTermResponse(BaseModel):
    """Public REST API response model for an approved glossary term."""

    term_id: str
    canonical_term: str
    aliases: list[str]
    category: GlossaryCategory
    difficulty: GlossaryDifficulty
    definition_text: str
    plain_meaning: str | None = None
    why_it_matters: str | None = None
    how_to_read: str | None = None
    simple_analogy: str | None = None
    common_misconceptions: list[str] = Field(default_factory=list)
    limitations: str | None = None
    related_term_ids: list[str] = Field(default_factory=list)
    history_note: str | None = None
    example_metric_id: str | None = None
    formula_id: str | None = None
    formula: FormulaDefinition | None = None
    metric_id: str | None = None
    status: GlossaryStatus
    source_refs: list[dict[str, Any]] = Field(default_factory=list)
    readable_citations: list[str] = Field(
        default_factory=list,
        description="Clean, human-readable citations without raw dicts or None values",
    )
    example_text: str | None = None
    reviewed_by: str | None = None
    audit_log: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class GlossarySearchResult(BaseModel):
    """Enriched search candidate with match score and highlight metadata."""

    term: GlossaryTermResponse
    matched_alias: str | None = None
    relevance_score: float = Field(..., description="BM25 or exact alias match score")
