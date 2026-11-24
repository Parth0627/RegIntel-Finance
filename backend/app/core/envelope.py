from datetime import UTC, datetime
from typing import Any, Generic, Literal, TypeVar
from uuid import uuid4

from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.logging import request_id_ctx

T = TypeVar("T")

ResponseStatus = Literal["ok", "partial", "error", "stale"]


class WarningItem(BaseModel):
    """Warning item specifying machine-readable code and human-readable message."""

    code: str
    message: str


class ResponseEnvelope(BaseModel, Generic[T]):
    """Shared API response envelope mandated by Part A6 of the RegIntel build guide."""

    schema_version: str = Field(default="1.0", description="Contract version")
    request_id: str = Field(description="Unique correlation ID for tracing and logging")
    corpus_version: str = Field(description="Corpus version as-of data retrieval")
    as_of: str = Field(description="ISO-8601 UTC timestamp of response generation")
    status: ResponseStatus = Field(description="Response status: ok | partial | error | stale")
    warnings: list[WarningItem] = Field(default_factory=list, description="Warnings or caveats")
    evidence_ids: list[str] = Field(
        default_factory=list,
        description="Evidence references backing data",
    )
    data: T | None = Field(default=None, description="Payload data")


def _resolve_request_id(provided_id: str | None = None) -> str:
    if provided_id:
        return provided_id
    ctx_id = request_id_ctx.get()
    if ctx_id:
        return ctx_id
    return str(uuid4())


def _resolve_corpus_version(provided_version: str | None = None) -> str:
    if provided_version:
        return provided_version
    return get_settings().CORPUS_VERSION


def create_envelope(
    status: ResponseStatus,
    data: Any = None,
    warnings: list[WarningItem | dict[str, str]] | None = None,
    evidence_ids: list[str] | None = None,
    request_id: str | None = None,
    corpus_version: str | None = None,
) -> ResponseEnvelope[Any]:
    """Constructs a shared response envelope with standard defaults."""
    normalized_warnings: list[WarningItem] = []
    if warnings:
        for w in warnings:
            if isinstance(w, dict):
                normalized_warnings.append(WarningItem(**w))
            else:
                normalized_warnings.append(w)

    return ResponseEnvelope[Any](
        schema_version="1.0",
        request_id=_resolve_request_id(request_id),
        corpus_version=_resolve_corpus_version(corpus_version),
        as_of=datetime.now(UTC).isoformat(),
        status=status,
        warnings=normalized_warnings,
        evidence_ids=evidence_ids or [],
        data=data,
    )


def ok_response(
    data: Any,
    warnings: list[WarningItem | dict[str, str]] | None = None,
    evidence_ids: list[str] | None = None,
    request_id: str | None = None,
) -> ResponseEnvelope[Any]:
    """Returns a successful response with status 'ok'."""
    return create_envelope(
        status="ok",
        data=data,
        warnings=warnings,
        evidence_ids=evidence_ids,
        request_id=request_id,
    )


def partial_response(
    data: Any,
    warnings: list[WarningItem | dict[str, str]] | None = None,
    evidence_ids: list[str] | None = None,
    request_id: str | None = None,
) -> ResponseEnvelope[Any]:
    """Returns a partial response with status 'partial'."""
    return create_envelope(
        status="partial",
        data=data,
        warnings=warnings,
        evidence_ids=evidence_ids,
        request_id=request_id,
    )


def stale_response(
    data: Any,
    warnings: list[WarningItem | dict[str, str]] | None = None,
    evidence_ids: list[str] | None = None,
    request_id: str | None = None,
) -> ResponseEnvelope[Any]:
    """Returns a response containing stale data with status 'stale'."""
    return create_envelope(
        status="stale",
        data=data,
        warnings=warnings,
        evidence_ids=evidence_ids,
        request_id=request_id,
    )


def error_response(
    code: str,
    message: str,
    warnings: list[WarningItem | dict[str, str]] | None = None,
    request_id: str | None = None,
    details: Any = None,
) -> ResponseEnvelope[Any]:
    """Returns an error response envelope with status 'error' and code/message in data."""
    return create_envelope(
        status="error",
        data={"error_code": code, "message": message, "details": details},
        warnings=warnings,
        request_id=request_id,
    )
