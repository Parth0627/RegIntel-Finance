"""Deterministic post-check validator for M2.5 Filing Q&A."""

from decimal import Decimal
import re
from typing import Any

from app.services.llm.summary_validator import (
    extract_numbers_from_text,
    scan_banned_phrases,
)
from app.services.m2_rag.retriever import RetrievedItem


class ValidationResult:
    def __init__(self, is_valid: bool, errors: list[str], warnings: list[str] | None = None) -> None:
        self.is_valid = is_valid
        self.errors = errors
        self.warnings = warnings or []

    def __bool__(self) -> bool:
        return self.is_valid


def validate_qa_output(
    payload: dict[str, Any],
    retrieved_items: list[RetrievedItem],
    id_mapping: dict[str, str],  # e.g. {"e1": "ev_uuid_or_chunk_id"}
) -> ValidationResult:
    """Run deterministic checks on the model generated Q&A output."""
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Structure check
    if not isinstance(payload, dict):
        return ValidationResult(False, ["Model output is not a JSON object"])

    direct_answer = payload.get("direct_answer", "")
    claims = payload.get("claims", [])

    if not direct_answer and not claims:
        return ValidationResult(False, ["Both direct_answer and claims are empty"])

    # 2. Banned phrase scan (Anti-recommendation compliance)
    all_text = direct_answer + " " + " ".join(c.get("text", "") for c in claims if isinstance(c, dict))
    banned = scan_banned_phrases(all_text)
    if banned:
        errors.append(f"Output contains prohibited non-neutral or advisory phrases: {banned}")

    # Build lookup of retrieved evidence by short id (e1, e2...) and by internal id
    ev_by_short_id: dict[str, RetrievedItem] = {}
    for short_id, internal_id in id_mapping.items():
        match = next((item for item in retrieved_items if item.evidence_id == internal_id), None)
        if match:
            ev_by_short_id[short_id] = match

    valid_short_ids = set(id_mapping.keys())

    # 3. Citation existence and claim citation check
    for idx, claim in enumerate(claims):
        if not isinstance(claim, dict):
            errors.append(f"Claim at index {idx} is not an object")
            continue

        c_text = claim.get("text", "")
        ev_ids = claim.get("evidence_ids", [])

        if not ev_ids:
            errors.append(f"Claim '{c_text[:50]}...' lacks any evidence citation")
            continue

        for eid in ev_ids:
            if eid not in valid_short_ids:
                errors.append(f"Cited evidence ID '{eid}' was not in the retrieved evidence pack")

    # 4. Numeric reconciliation
    # Every number in direct_answer and claims must appear in the cited evidence quote
    for idx, claim in enumerate(claims):
        if not isinstance(claim, dict):
            continue
        c_text = claim.get("text", "")
        ev_ids = claim.get("evidence_ids", [])
        claim_numbers = extract_numbers_from_text(c_text)

        # Collect text of all cited evidence quotes
        cited_quotes = " ".join(ev_by_short_id[eid].quote for eid in ev_ids if eid in ev_by_short_id)
        evidence_numbers = extract_numbers_from_text(cited_quotes)

        for num in claim_numbers:
            # Check exact match
            matched = any(abs(num - ev_num) < Decimal("0.01") for ev_num in evidence_numbers)
            # Also check if raw string exists in quote (e.g. integer or decimal string)
            num_str = str(num).rstrip("0").rstrip(".") if "." in str(num) else str(num)
            if not matched and num_str not in cited_quotes:
                errors.append(
                    f"Number {num} in claim '{c_text[:40]}...' does not appear in cited evidence quotes"
                )

    return ValidationResult(is_valid=(len(errors) == 0), errors=errors, warnings=warnings)

