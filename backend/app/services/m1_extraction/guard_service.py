import uuid
from decimal import Decimal, InvalidOperation
from typing import Any

from app.models.extraction import CandidateStatus, ClosedRelationType
from app.schemas.extraction import RawCandidateFact


def normalize_whitespace(s: str) -> str:
    """Normalize consecutive whitespace and line breaks into single spaces."""
    return " ".join(s.split())


class GuardResult:
    """Outcome of deterministic post-LLM validation."""

    def __init__(
        self,
        is_valid: bool,
        candidate_data: dict[str, Any] | None = None,
        rejection_reason: str | None = None,
        rejected_data: dict[str, Any] | None = None,
    ) -> None:
        self.is_valid = is_valid
        self.candidate_data = candidate_data
        self.rejection_reason = rejection_reason
        self.rejected_data = rejected_data


class PostLLMGuard:
    """Deterministic, zero-LLM verification guard enforcing verbatim evidence grounding."""

    ALLOWED_RELATIONS: set[str] = {r.value for r in ClosedRelationType}

    @classmethod
    def validate_candidate(
        cls,
        raw_candidate: RawCandidateFact | dict[str, Any],
        expected_chunk_id: str,
        chunk_text: str,
        chunk_page: int,
        run_id: str,
        supplied_chunk_ids: set[str] | None = None,
    ) -> GuardResult:
        """Validate an extracted candidate against deterministic grounding rules."""
        # Convert to dict if pydantic model
        if isinstance(raw_candidate, RawCandidateFact):
            raw_dict = raw_candidate.model_dump()
        else:
            raw_dict = dict(raw_candidate)

        # 1. Chunk ID Supplied Check (Guard c)
        if supplied_chunk_ids is not None and expected_chunk_id not in supplied_chunk_ids:
            return GuardResult(
                is_valid=False,
                rejection_reason=(
                    f"UNKNOWN_CHUNK_ID: chunk {expected_chunk_id} was not supplied in prompt"
                ),
                rejected_data={
                    "run_id": run_id,
                    "evidence_chunk_id": expected_chunk_id,
                    "reason": "UNKNOWN_CHUNK_ID",
                    "raw_candidate_json": raw_dict,
                },
            )

        # 2. Schema Validation (Guard d)
        subject = str(raw_dict.get("subject", "")).strip()
        obj = str(raw_dict.get("object", "")).strip()
        if not subject or not obj:
            return GuardResult(
                is_valid=False,
                rejection_reason="SCHEMA_VALIDATION_FAILED: subject and object must be non-empty",
                rejected_data={
                    "run_id": run_id,
                    "evidence_chunk_id": expected_chunk_id,
                    "reason": "SCHEMA_VALIDATION_FAILED",
                    "raw_candidate_json": raw_dict,
                },
            )

        # 3. Closed Relation Type Check (Guard b)
        rel_type = str(raw_dict.get("relation_type", "")).strip().upper()
        if rel_type not in cls.ALLOWED_RELATIONS:
            allowed_sorted = sorted(cls.ALLOWED_RELATIONS)
            return GuardResult(
                is_valid=False,
                rejection_reason=(
                    f"INVALID_RELATION_TYPE: '{rel_type}' not in closed set {allowed_sorted}"
                ),
                rejected_data={
                    "run_id": run_id,
                    "evidence_chunk_id": expected_chunk_id,
                    "reason": f"INVALID_RELATION_TYPE: {rel_type}",
                    "raw_candidate_json": raw_dict,
                },
            )

        # 4. Verbatim Quote Substring Check (Guard a)
        quote = str(raw_dict.get("evidence_quote", "")).strip()
        if not quote:
            return GuardResult(
                is_valid=False,
                rejection_reason="QUOTE_NOT_SUBSTRING: evidence_quote is empty",
                rejected_data={
                    "run_id": run_id,
                    "evidence_chunk_id": expected_chunk_id,
                    "reason": "QUOTE_NOT_SUBSTRING: empty quote",
                    "raw_candidate_json": raw_dict,
                },
            )

        norm_quote = normalize_whitespace(quote)
        norm_chunk = normalize_whitespace(chunk_text)

        if norm_quote not in norm_chunk:
            return GuardResult(
                is_valid=False,
                rejection_reason=(
                    "QUOTE_NOT_SUBSTRING: quote is not a verbatim substring of source chunk text"
                ),
                rejected_data={
                    "run_id": run_id,
                    "evidence_chunk_id": expected_chunk_id,
                    "reason": "QUOTE_NOT_SUBSTRING",
                    "raw_candidate_json": raw_dict,
                },
            )

        # 5. Numeric value conversion to Decimal
        raw_val = raw_dict.get("value")
        val_numeric: Decimal | None = None
        if raw_val is not None and str(raw_val).strip() != "":
            clean_val_str = str(raw_val).replace(",", "").strip()
            # If percentage sign is in value, strip it
            clean_val_str = clean_val_str.rstrip("%").strip()
            try:
                val_numeric = Decimal(clean_val_str)
            except (InvalidOperation, TypeError):
                # If numeric conversion fails, keep None
                val_numeric = None

        candidate_data = {
            "candidate_id": str(uuid.uuid4()),
            "run_id": str(run_id),
            "subject_mention": subject,
            "subject_entity_id": None,
            "relation_type": rel_type,
            "object_mention": obj,
            "object_entity_id": None,
            "value_numeric": val_numeric,
            "unit": raw_dict.get("unit"),
            "period": raw_dict.get("period"),
            "basis": raw_dict.get("basis"),
            "evidence_chunk_id": str(expected_chunk_id),
            "evidence_page": chunk_page,
            "evidence_quote": quote,
            "evidence_bbox": raw_dict.get("evidence_bbox"),
            "confidence": 0.900,
            "status": CandidateStatus.CANDIDATE,
            "raw_llm_json": raw_dict,
        }

        return GuardResult(is_valid=True, candidate_data=candidate_data)
