"""RegIntel Finance - Module 3 Terms and Context Resolver Schemas (M3.2).

Pydantic schemas for the deterministic POST /v1/terms/explain endpoint.
Grounds financial terms against clicked facts, formulas, and evidence citations.
"""

from decimal import Decimal
from typing import Any
from pydantic import BaseModel, Field

from app.schemas.glossary import GlossarySearchResult, GlossaryTermResponse
from app.schemas.values import ValueObject
from app.services.market.formula_registry import FormulaDefinition


class TermExplainRequest(BaseModel):
    """Input payload for explaining a financial term in context."""

    term_id: str = Field(..., description="Term ID, canonical term, or alias clicked by the learner")
    metric_id: str | None = Field(None, description="Optional metric ID if linked from scorecard or fact")
    period: str | None = Field(None, description="Financial period (e.g., FY24, FY2024, Q1FY25)")
    evidence_ids: list[str] = Field(default_factory=list, description="Evidence IDs attached to clicked context")
    company_id: str | None = Field(None, description="Optional company ID or canonical company name")
    learner_level: str = Field("beginner", description="Learner level: beginner, intermediate, advanced")
    fact_id: str | None = Field(None, description="Direct fact ID clicked in filing facts table")
    basis: str | None = Field(None, description="Reporting basis: consolidated or standalone")
    clicked_value: Decimal | None = Field(None, description="Explicit value clicked by user, if any")
    enable_llm_paraphrase: bool | None = Field(
        None, description="Optional toggle for LLM paraphrase fluency layer; if None, follows global setting"
    )


class EvidenceChip(BaseModel):
    """Citation chip linking to exact PDF evidence coordinates and quote."""

    evidence_id: str = Field(..., description="Unique evidence span identifier")
    quote: str = Field(..., description="Verbatim quote from filing passage")
    page: int | None = Field(None, description="PDF page number")
    section_path: str | None = Field(None, description="Document section path")
    version_id: str | None = Field(None, description="Document version ID")


class WorkedExampleInput(BaseModel):
    """Single input variable used in a worked example."""

    name: str = Field(..., description="Display name of the input variable")
    value: Decimal = Field(..., description="Exact numeric value")
    unit: str = Field(..., description="Unit of measurement (INR_CRORE, INR, PERCENT, etc.)")
    is_synthetic: bool = Field(False, description="Whether this input is synthetic or real company data")
    evidence_ids: list[str] = Field(default_factory=list, description="Evidence citations supporting this input")


class WorkedExampleStep(BaseModel):
    """Individual reproducible arithmetic step in the worked example."""

    step_number: int = Field(..., description="1-based step order")
    title: str = Field(..., description="Step header")
    description: str = Field(..., description="Plain-language description of this arithmetic step")
    expression: str = Field(..., description="Mathematical substitution expression")
    result: str = Field(..., description="Intermediate or final computed value")


class WorkedExample(BaseModel):
    """Step-by-step arithmetic worked example with strict synthetic/real labeling."""

    is_synthetic: bool = Field(..., description="True if synthetic hypothetical data; False if real company filing data")
    example_label: str = Field(
        ...,
        description="Visible label, e.g. 'Synthetic example, not company data' or 'Actual company filing data'",
    )
    provenance_badge: str = Field(
        "SYNTHETIC",
        description="Provenance classification badge: FILING_VERIFIED, PROVIDER_REPORTED, DERIVED, or SYNTHETIC",
    )
    calculation_expression: str = Field(..., description="Formula algebraic expression")
    inputs: dict[str, WorkedExampleInput] = Field(default_factory=dict, description="Variables plugged into the formula")
    steps: list[WorkedExampleStep] = Field(default_factory=list, description="Step-by-step reproducible calculation")
    result_value: Decimal | None = Field(None, description="Final calculated result as Decimal, or None if zero denominator")
    result_unit: str = Field(..., description="Result unit (PERCENT, RATIO, INR, INR_CRORE, etc.)")
    interpretation: str = Field(..., description="Pedagogical interpretation of the resulting number")


class DifficultyExplanation(BaseModel):
    """Tailored explanation adapted to the learner's chosen proficiency tier."""

    level: str = Field(..., description="beginner, intermediate, or advanced")
    title: str = Field(..., description="Pedagogical concept title")
    summary: str = Field(..., description="Short executive summary")
    detail: str = Field(..., description="In-depth conceptual explanation")
    key_takeaways: list[str] = Field(default_factory=list, description="Core educational takeaways")


class ParaphraseSegment(BaseModel):
    """Educational segment within the grounded paraphrase."""

    text: str = Field(..., description="Educational sentence or paragraph")
    evidence_ids: list[str] = Field(default_factory=list, description="Grounding evidence IDs cited in this segment")
    term_id: str | None = Field(None, description="Optional glossary term ID if defining a specific term")


class ParaphrasedExplanation(BaseModel):
    """Verified fluency layer adapted by Gemini with strict deterministic post-checks."""

    level: str = Field(..., description="Learner level (beginner, intermediate, advanced)")
    segments: list[ParaphraseSegment] = Field(default_factory=list, description="Structured verified segments")
    formula_expression: str = Field(..., description="Exact formula expression from registry")
    source: str = Field("gemini_paraphrase", description="'gemini_paraphrase' or 'template_fallback'")
    is_verified: bool = Field(True, description="True if passed all deterministic post-checks")
    rejection_reason: str | None = Field(None, description="Reason if paraphrase failed verification")


class BoundContext(BaseModel):
    """Bound contextual entities, periods, and clicked fact details."""

    company_id: str | None = Field(None, description="Resolved company ID")
    company_name: str | None = Field(None, description="Resolved company canonical name")
    metric_id: str | None = Field(None, description="Resolved metric ID")
    period: str | None = Field(None, description="Resolved fiscal period")
    basis: str | None = Field(None, description="Resolved reporting basis (consolidated/standalone)")
    clicked_value: Decimal | None = Field(None, description="Value clicked by the learner")
    unit: str | None = Field(None, description="Unit of the clicked value")
    fact_ids: list[str] = Field(default_factory=list, description="IDs of underlying validated facts")
    value_object: ValueObject | None = Field(None, description="Institutional provenance ValueObject if available")


class TermExplainResponse(BaseModel):
    """Response envelope for POST /v1/terms/explain."""

    status: str = Field("ok", description="'ok' or 'clarification_required'")
    needs_clarification: bool = Field(False, description="True if term could not be uniquely resolved")
    clarification_message: str | None = Field(None, description="Message prompting learner to pick a term")
    suggestions: list[GlossarySearchResult] = Field(default_factory=list, description="Ranked suggestions for clarification")
    term: GlossaryTermResponse | None = Field(None, description="Resolved approved glossary term")
    context: BoundContext | None = Field(None, description="Bound corporate and metric context")
    formula: FormulaDefinition | None = Field(None, description="Approved formula specification from registry")
    worked_example: WorkedExample | None = Field(None, description="Deterministic step-by-step worked example")
    provenance_badge: str = Field(
        "SYNTHETIC",
        description="Provenance classification badge: FILING_VERIFIED, PROVIDER_REPORTED, DERIVED, or SYNTHETIC",
    )
    difficulty_explanation: DifficultyExplanation | None = Field(None, description="Tiered explanation")
    paraphrased_explanation: ParaphrasedExplanation | None = Field(
        None, description="Optional verified fluency paraphrase generated by Gemini"
    )
    evidence_chips: list[EvidenceChip] = Field(default_factory=list, description="Filing evidence citations")
    warnings: list[str] = Field(default_factory=list, description="Discrepancy warnings (period/basis mismatch, zero denominator)")


# --- M3.7 Knowledge Base and Example Engine Schemas ---


class TrendPoint(BaseModel):
    """Historical data point for a multi-period metric trend."""

    period: str = Field(..., description="Reporting fiscal period or duration, e.g. FY2022, FY2023, FY2024")
    value: Decimal | None = Field(default=None, description="Reported or computed metric value as Decimal")
    unit: str | None = Field(default=None, description="Measurement unit (e.g. PERCENT, INR_CRORE, RATIO)")
    provenance_class: str = Field(default="SYNTHETIC", description="FILING_VERIFIED, PROVIDER_REPORTED, DERIVED, SYNTHETIC")
    evidence_ids: list[str] = Field(default_factory=list, description="Grounding evidence IDs for verified values")
    is_available: bool = Field(default=True, description="Whether data for this period was available")
    unavailable_reason: str | None = Field(default=None, description="Explicit reason if value is not available")


class PeerContext(BaseModel):
    """Sector, size bucket, and relative distribution context for the metric."""

    sector: str | None = Field(default=None, description="Industry sector (e.g. Solar Energy, Information Technology)")
    size_bucket: str | None = Field(default=None, description="Market size bucket (LARGE, MID, SMALL, MICRO)")
    sector_median: Decimal | None = Field(default=None, description="Median metric value across peers in same sector")
    peer_percentile: Decimal | None = Field(default=None, description="Percentile rank (0-100) among peers")
    peer_count: int | None = Field(default=None, description="Total number of peers compared")
    peer_comparison_note: str | None = Field(default=None, description="Neutral contextual observation comparing to peers")


class ExampleOption(BaseModel):
    """Available company/stock option for generating worked examples."""

    option_id: str = Field(..., description="Unique key, e.g. instrument_id, symbol, or 'synthetic'")
    instrument_id: str | None = Field(default=None, description="Linked market instrument UUID if real security")
    display_name: str = Field(..., description="User-facing label (e.g. 'Waaree Energies Limited (real filing data)')")
    data_source_label: str = Field(..., description="e.g. 'Real filing data (audited)', 'Provider reported', or 'Synthetic'")
    is_synthetic: bool = Field(default=False, description="True if hypothetical synthetic model")
    provenance_badge: str = Field(default="SYNTHETIC", description="FILING_VERIFIED, PROVIDER_REPORTED, or SYNTHETIC")


class TermExampleRequest(BaseModel):
    """Payload to request an ExampleCard for a term."""

    term_id: str = Field(..., description="Approved glossary term ID or canonical slug")
    instrument_id: str | None = Field(default=None, description="Optional instrument UUID or symbol; if omitted, defaults to synthetic")
    level: str = Field(default="intermediate", description="Learner level: beginner, intermediate, advanced")


class ExampleCard(BaseModel):
    """Deterministic, pedagogical worked example card grounded in real or synthetic data."""

    term_id: str = Field(..., description="Canonical glossary term ID")
    canonical_term: str = Field(..., description="Human-readable term name")
    instrument_id: str | None = Field(default=None, description="Resolved instrument ID or None if synthetic")
    instrument_name: str | None = Field(default=None, description="Resolved company or stock name")
    is_synthetic: bool = Field(..., description="True if purely hypothetical synthetic data")
    example_label: str = Field(..., description="'Synthetic example, not company data' or 'Actual company data'")
    provenance_badge: str = Field(default="SYNTHETIC", description="FILING_VERIFIED, PROVIDER_REPORTED, DERIVED, SYNTHETIC")
    formula_expression: str | None = Field(default=None, description="Algebraic formula expression if applicable")
    inputs: dict[str, ValueObject] = Field(default_factory=dict, description="Variables used in calculation as ValueObjects")
    calculation_steps: list[WorkedExampleStep] = Field(default_factory=list, description="Step-by-step reproducible calculation")
    result_value: Decimal | None = Field(default=None, description="Final calculated result as Decimal, or None if not meaningful")
    result_unit: str = Field(default="PERCENT", description="Result unit (e.g. PERCENT, RATIO, INR, INR_CRORE)")
    is_meaningful: bool = Field(default=True, description="False if mathematically invalid or undefined (e.g. negative PE)")
    not_meaningful_reason: str | None = Field(default=None, description="Explanation when is_meaningful is False")
    is_comparable: bool = Field(default=True, description="False for financial sector exclusions (banks/NBFCs)")
    not_comparable_reason: str | None = Field(default=None, description="Explanation when metric is not comparable for sector")
    missing_inputs_note: str | None = Field(default=None, description="Note explaining missing periods or variables")
    historical_trend: list[TrendPoint] = Field(default_factory=list, description="Multi-period trend values")
    peer_context: PeerContext | None = Field(default=None, description="Sector and size context")
    reading_sentences: list[str] = Field(default_factory=list, description="Fixed neutral template reading sentences describing numbers")
    interpretation: str = Field(..., description="Neutral pedagogical takeaway describing standard financial reading")
    disclaimer: str = Field(
        default="Educational demonstration only. Not investment advice or a solicitation to buy/sell any security.",
        description="Mandatory regulatory disclaimer",
    )
