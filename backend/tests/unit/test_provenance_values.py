"""Unit tests for ValueObject, ProvenanceClass inheritance, and strict evidence constraints."""

from datetime import datetime, timezone
from decimal import Decimal
import pytest
from pydantic import ValidationError

from app.schemas.values import (
    ProvenanceClass,
    QualityFlag,
    ValueObject,
    compute_derived_provenance,
)


def test_value_object_filing_verified_allows_evidence():
    vo = ValueObject(
        value=Decimal("123.45"),
        unit="INR_CRORE",
        period="FY2024",
        basis="CONSOLIDATED",
        as_of=datetime.now(timezone.utc),
        source_name="SEBI DRHP Filing",
        provenance_class=ProvenanceClass.FILING_VERIFIED,
        evidence_ids=["ev-001", "ev-002"],
    )
    assert vo.value == Decimal("123.45")
    assert len(vo.evidence_ids) == 2


def test_value_object_non_filing_verified_rejects_evidence():
    with pytest.raises(ValidationError) as exc_info:
        ValueObject(
            value=Decimal("15.2"),
            unit="RATIO",
            period="TTM",
            basis="STANDALONE",
            as_of=datetime.now(timezone.utc),
            source_name="Yahoo Finance (unofficial)",
            provenance_class=ProvenanceClass.PROVIDER_REPORTED,
            evidence_ids=["ev-fake-123"],
        )
    assert "evidence_ids are restricted strictly to FILING_VERIFIED" in str(exc_info.value)


def test_value_object_csv_imported_rejects_evidence():
    with pytest.raises(ValidationError):
        ValueObject(
            value=Decimal("65.4"),
            unit="PERCENT",
            period="Q2FY25",
            source_name="NSE Shareholding Pattern",
            provenance_class=ProvenanceClass.CSV_IMPORTED,
            evidence_ids=["ev-csv-001"],
        )


def test_provenance_inheritance_weakest_wins():
    # 1. Filing verified + Provider reported -> Provider reported wins
    classes1 = [ProvenanceClass.FILING_VERIFIED, ProvenanceClass.PROVIDER_REPORTED]
    assert compute_derived_provenance(classes1) == ProvenanceClass.PROVIDER_REPORTED

    # 2. Filing verified + CSV imported -> CSV imported wins
    classes2 = [ProvenanceClass.FILING_VERIFIED, ProvenanceClass.CSV_IMPORTED]
    assert compute_derived_provenance(classes2) == ProvenanceClass.CSV_IMPORTED

    # 3. All filing verified -> Filing verified
    classes3 = [ProvenanceClass.FILING_VERIFIED, ProvenanceClass.FILING_VERIFIED]
    assert compute_derived_provenance(classes3) == ProvenanceClass.FILING_VERIFIED

    # 4. Mixed all three -> Provider reported wins (weakest)
    classes4 = [
        ProvenanceClass.FILING_VERIFIED,
        ProvenanceClass.CSV_IMPORTED,
        ProvenanceClass.PROVIDER_REPORTED,
    ]
    assert compute_derived_provenance(classes4) == ProvenanceClass.PROVIDER_REPORTED

    # 5. Empty inputs -> DERIVED
    assert compute_derived_provenance([]) == ProvenanceClass.DERIVED


def test_value_object_missing_with_quality_flag():
    vo = ValueObject(
        value=None,
        unit="RATIO",
        source_name="Yahoo Finance (unofficial)",
        provenance_class=ProvenanceClass.PROVIDER_REPORTED,
        quality_flags=[QualityFlag.MISSING, QualityFlag.NEGATIVE_EARNINGS],
        reason="Negative earnings (loss-making in TTM period); P/E is not meaningful",
    )
    assert vo.value is None
    assert QualityFlag.NEGATIVE_EARNINGS in vo.quality_flags
    assert "Negative earnings" in vo.reason

