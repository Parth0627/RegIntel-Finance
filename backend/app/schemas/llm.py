"""Schemas for LLM Summaries, Fact Packs, and Validation Checks."""

from typing import Any, Literal
from pydantic import BaseModel, Field


class FactPackValue(BaseModel):
    id: str = Field(description="Short reference id like v1, v2")
    metric_id: str
    instrument_id: str
    value: Any
    display_value: str
    unit: str
    period: str | None = None
    provenance: str
    quality_flags: list[str] = Field(default_factory=list)


class FactPackInstrument(BaseModel):
    id: str
    canonical_name: str
    symbol: str
    isin: str | None = None
    sector: str
    size_bucket: str


class FactPack(BaseModel):
    instruments: list[FactPackInstrument]
    values: list[FactPackValue]
    value_lookup: dict[str, FactPackValue] = Field(default_factory=dict)
    leaders: list[dict[str, Any]] = Field(default_factory=list)
    comparability_warnings: list[str] = Field(default_factory=list)
    data_gaps: list[str] = Field(default_factory=list)
    tier: Literal["BEGINNER", "EXPERT"] = "BEGINNER"
    as_of: str
    insights: list[dict[str, Any]] = Field(default_factory=list)
    education_notes: dict[str, dict[str, str]] = Field(default_factory=dict)
    simple_summary: dict[str, Any] = Field(default_factory=dict)
    data_origin: str = Field(default="REAL")
    # Per-value source details for in-app marker popovers. Excluded from model_dump(), so it is
    # never sent to the LLM and does not change the summary cache key.
    value_refs: dict[str, dict[str, Any]] = Field(default_factory=dict, exclude=True)


class SummaryBullet(BaseModel):
    text: str
    value_ids: list[str] = Field(default_factory=list)
    instrument_ids: list[str] = Field(default_factory=list)


class SummarySection(BaseModel):
    key: str
    title: str
    bullets: list[SummaryBullet] = Field(default_factory=list)


class AudienceBullet(BaseModel):
    text: str
    value_ids: list[str] = Field(default_factory=list)


class SimpleTakeaway(BaseModel):
    """M2.4e Plain-language beginner takeaway with relative wording and on-tap glossary link."""
    text: str
    plain_meaning: str | None = None
    metric_id: str | None = None
    term_id: str | None = None
    value_ids: list[str] = Field(default_factory=list)


class LlmSummaryPayload(BaseModel):
    sections: list[SummarySection] = Field(default_factory=list)
    beginner_summary: list[AudienceBullet] = Field(default_factory=list)
    expert_summary: list[AudienceBullet] = Field(default_factory=list)
    data_gaps: list[str] = Field(default_factory=list)
    # M2.4e Simple View additions
    lead_sentence: str | None = None
    simple_takeaways: list[SimpleTakeaway] = Field(default_factory=list)
    suggested_questions: list[str] = Field(default_factory=list)


class SummaryCheckResult(BaseModel):
    schema_valid: bool = True
    all_value_ids_exist: bool = True
    numbers_match: bool = True
    comparative_claims_valid: bool = True
    banned_phrases_found: list[str] = Field(default_factory=list)
    all_instruments_valid: bool = True
    length_within_limits: bool = True
    passed: bool = True
    errors: list[str] = Field(default_factory=list)


class SummaryResponseData(BaseModel):
    summary: LlmSummaryPayload
    fact_pack_hash: str
    generated_by: str
    source_path: Literal["groq", "gemini", "template"]
    model_id: str
    prompt_version: str
    cached: bool = False
    as_of: str
    disclaimer: str
    ai_notice: str
    data_origin: str = Field(default="REAL")
    check_results: SummaryCheckResult | None = None
    # Marker id (v1, v2, ...) -> value, unit, period, as-of, source name, provenance, evidence ids
    value_refs: dict[str, dict[str, Any]] = Field(default_factory=dict)

