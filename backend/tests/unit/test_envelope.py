from uuid import UUID

from app.core.envelope import (
    ResponseEnvelope,
    WarningItem,
    error_response,
    ok_response,
    partial_response,
    stale_response,
)


def test_ok_response_structure() -> None:
    data = {"company": "Waaree Energies", "revenue_cr": 11398}
    envelope = ok_response(data=data, evidence_ids=["ev_1234"])

    assert envelope.schema_version == "1.0"
    assert envelope.status == "ok"
    assert envelope.data == data
    assert envelope.evidence_ids == ["ev_1234"]
    assert envelope.warnings == []
    # Verify request_id is valid UUID
    UUID(envelope.request_id)
    assert envelope.as_of is not None


def test_partial_response_with_warnings() -> None:
    data = {"company": "Premier Energies"}
    warnings = [WarningItem(code="STALE_DATA", message="Data older than 30 days")]
    envelope = partial_response(data=data, warnings=warnings)

    assert envelope.status == "partial"
    assert len(envelope.warnings) == 1
    assert envelope.warnings[0].code == "STALE_DATA"


def test_stale_response_structure() -> None:
    envelope = stale_response(data={"price": 100.5})
    assert envelope.status == "stale"


def test_error_response_structure() -> None:
    envelope = error_response(
        code="UNSUPPORTED_BASIS",
        message="Cannot compare standalone with consolidated basis",
        details={"requested": "mixed"},
    )

    assert envelope.status == "error"
    assert envelope.data is not None
    assert envelope.data["error_code"] == "UNSUPPORTED_BASIS"
    assert "standalone" in envelope.data["message"]
    assert envelope.data["details"] == {"requested": "mixed"}


def test_response_envelope_json_serialization() -> None:
    envelope = ok_response(data={"test": True})
    serialized = envelope.model_dump_json()
    deserialized = ResponseEnvelope[dict[str, bool]].model_validate_json(serialized)

    assert deserialized.status == "ok"
    assert deserialized.data == {"test": True}
