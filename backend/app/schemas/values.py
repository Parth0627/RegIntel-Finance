"""RegIntel Finance - Provenance Value Object & Quality Flag Specification.

Adheres strictly to Revised M2 Part 1 & Part 4 (Rules 1, 2, 4):
- ValueObject encapsulates every metric value with explicit provenance.
- Provenance inheritance rule for DERIVED values: weakest input wins
  (order: FILING_VERIFIED > CSV_IMPORTED > PROVIDER_REPORTED).
- evidence_ids are permitted strictly when provenance_class == FILING_VERIFIED.
"""

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class ProvenanceClass(str, Enum):
    """Five distinct tiers of data trust and grounding."""
    FILING_VERIFIED = "FILING_VERIFIED"      # From M1 verified filing facts -> opens PDF page/quote
    CSV_IMPORTED = "CSV_IMPORTED"            # Curated institutional CSV dataset
    PROVIDER_REPORTED = "PROVIDER_REPORTED"  # External market broker or quote provider
    DERIVED = "DERIVED"                      # Computed internally from other values
    SYNTHETIC = "SYNTHETIC"                  # Clearly labeled hypothetical example


class QualityFlag(str, Enum):
    """Hygiene and comparability annotations for financial values."""
    MISSING = "MISSING"
    STALE = "STALE"
    UNIT_UNCERTAIN = "UNIT_UNCERTAIN"
    LOW_HISTORY = "LOW_HISTORY"
    UNADJUSTED_PRICES = "UNADJUSTED_PRICES"
    NEGATIVE_EARNINGS = "NEGATIVE_EARNINGS"
    NOT_COMPARABLE_FINANCIAL_SECTOR = "NOT_COMPARABLE_FINANCIAL_SECTOR"
    SOURCE_MISMATCH = "SOURCE_MISMATCH"
    ESTIMATED_NONE = "ESTIMATED_NONE"
    DATA_SUSPECT = "DATA_SUSPECT"
    ILLUSTRATIVE = "ILLUSTRATIVE"  # placeholder figure, not real data
    NOT_YET_SOURCED = "NOT_YET_SOURCED"  # no verified source is connected for this metric yet


PROVENANCE_STRENGTH_ORDER: list[ProvenanceClass] = [
    ProvenanceClass.PROVIDER_REPORTED,  # Weakest (index 0)
    ProvenanceClass.CSV_IMPORTED,       # Medium (index 1)
    ProvenanceClass.FILING_VERIFIED,    # Strongest (index 2)
]


def compute_derived_provenance(input_classes: Sequence[ProvenanceClass]) -> ProvenanceClass:
    """Computes inherited provenance for DERIVED metrics: weakest input class wins.
    
    Ranking (weakest to strongest):
    PROVIDER_REPORTED < CSV_IMPORTED < FILING_VERIFIED
    
    If any input is DERIVED, its own inherited class should be resolved first.
    """
    if not input_classes:
        return ProvenanceClass.DERIVED

    clean_inputs: list[ProvenanceClass] = []
    for c in input_classes:
        if c == ProvenanceClass.DERIVED:
            continue
        clean_inputs.append(c)

    if not clean_inputs:
        return ProvenanceClass.DERIVED

    # Weakest has the lowest index in PROVENANCE_STRENGTH_ORDER
    min_index = len(PROVENANCE_STRENGTH_ORDER)
    for c in clean_inputs:
        if c in PROVENANCE_STRENGTH_ORDER:
            idx = PROVENANCE_STRENGTH_ORDER.index(c)
            if idx < min_index:
                min_index = idx

    if min_index < len(PROVENANCE_STRENGTH_ORDER):
        return PROVENANCE_STRENGTH_ORDER[min_index]

    return ProvenanceClass.DERIVED


class ValueObject(BaseModel):
    """Universal institutional value envelope carrying audit-grade provenance and quality tags."""
    value: Decimal | None = Field(default=None, description="Exact financial or ratio value as Decimal")
    unit: str | None = Field(default=None, description="Currency, percentage or dimension unit (e.g. INR_CRORE, PERCENT, RATIO)")
    period: str | None = Field(default=None, description="Fiscal reporting window, e.g. FY2024, TTM, Q2FY25")
    basis: str | None = Field(default=None, description="Accounting consolidation basis (CONSOLIDATED | STANDALONE)")
    as_of: datetime | None = Field(default=None, description="Timestamp when value was observed or refreshed")
    source_name: str = Field(..., description="Name of source (e.g. 'SEBI DRHP', 'NSE', 'Yahoo Finance (unofficial)')")
    provenance_class: ProvenanceClass = Field(..., description="Trust tier of the data point")
    evidence_ids: list[str] = Field(default_factory=list, description="Grounding citation IDs; permitted ONLY for FILING_VERIFIED")
    input_value_ids: list[str] = Field(default_factory=list, description="IDs of component values if this metric is DERIVED")
    quality_flags: list[QualityFlag] = Field(default_factory=list, description="Comparability and freshness flags")
    reason: str | None = Field(default=None, description="Explanation if value is missing or not comparable")

    @model_validator(mode="after")
    def validate_evidence_ids_restricted_to_filing_verified(self) -> "ValueObject":
        if self.evidence_ids and self.provenance_class != ProvenanceClass.FILING_VERIFIED:
            raise ValueError(
                f"evidence_ids are restricted strictly to FILING_VERIFIED values. "
                f"Found {len(self.evidence_ids)} citations on provenance_class={self.provenance_class.value}"
            )
        return self

    @field_validator("value", mode="before")
    @classmethod
    def coerce_decimal_value(cls, v: Any) -> Decimal | None:
        if v is None or v == "":
            return None
        if isinstance(v, Decimal):
            return v
        try:
            return Decimal(str(v))
        except Exception as exc:
            raise ValueError(f"Could not coerce {v} to Decimal: {exc}") from exc

