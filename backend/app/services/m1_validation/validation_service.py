"""Validation Service orchestrating the deterministic check suite and transactional acceptance."""

import logging
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.models.entities import EntityType
from app.models.extraction import CandidateFact
from app.models.validation import Fact, FactStatus
from app.repositories.entity_repository import EntityRepository
from app.repositories.validation_repository import ValidationRepository, compute_fact_key
from app.services.m1_validation.checks import (
    check_conflict_detection,
    check_entity_evidence,
    check_numeric_consistency,
    check_relation_support,
    check_temporal_consistency,
    check_type_constraint,
)

logger = logging.getLogger(__name__)


class ValidationService:
    """Coordinates deterministic checks, evidence creation, and outbox emission."""

    def __init__(
        self,
        validation_repo: ValidationRepository,
        entity_repo: EntityRepository,
    ) -> None:
        self.val_repo = validation_repo
        self.entity_repo = entity_repo

    async def validate_candidate_fact(
        self,
        candidate: CandidateFact,
        version_id: str,
        filing_date: datetime | str | None = None,
    ) -> Fact:
        """Runs the 6 deterministic checks on a candidate and commits transactionally."""
        # 1. Fetch entity metadata & aliases for mention matching
        subject_names = [candidate.subject_mention]
        subject_type: EntityType | str | None = None
        if candidate.subject_entity_id:
            subj_entity = await self.entity_repo.get_entity_by_id(candidate.subject_entity_id)
            if subj_entity:
                subject_names.append(subj_entity.canonical_name)
                subject_type = subj_entity.entity_type
                if subj_entity.aliases:
                    subject_names.extend(a.alias_text for a in subj_entity.aliases)

        object_names = [candidate.object_mention] if candidate.object_mention else []
        object_type: EntityType | str | None = None
        if candidate.object_entity_id:
            obj_entity = await self.entity_repo.get_entity_by_id(candidate.object_entity_id)
            if obj_entity:
                object_names.append(obj_entity.canonical_name)
                object_type = obj_entity.entity_type
                if obj_entity.aliases:
                    object_names.extend(a.alias_text for a in obj_entity.aliases)

        # 2. Cumulative ownership sum
        existing_ownership = Decimal("0")
        if candidate.unit and "%" in candidate.unit:
            existing_ownership = await self.val_repo.get_ownership_sum(
                object_entity_id=candidate.object_entity_id,
                period=candidate.period,
            )

        # 3. Existing facts for conflict detection
        matching_existing = await self.val_repo.get_facts_for_conflict_check(
            subject_entity_id=candidate.subject_entity_id,
            relation_type=candidate.relation_type,
            object_entity_id=candidate.object_entity_id,
            period=candidate.period,
            basis=candidate.basis,
        )

        # 4. Run all 6 pure deterministic checks
        quote = candidate.evidence_quote or ""

        # Check 1: ENTITY_EVIDENCE
        c1_passed, c1_detail = check_entity_evidence(
            subject_names=subject_names,
            object_names=object_names,
            quote=quote,
            is_numeric_only=not bool(object_names),
        )

        # Check 2: RELATION_SUPPORT
        c2_passed, c2_detail = check_relation_support(
            relation_type=candidate.relation_type,
            quote=quote,
        )

        # Check 3: TYPE_CONSTRAINT
        c3_passed, c3_detail = check_type_constraint(
            subject_type=subject_type,
            relation_type=candidate.relation_type,
            object_type=object_type,
        )

        # Check 4: NUMERIC_CONSISTENCY
        c4_passed, c4_detail = check_numeric_consistency(
            value_numeric=candidate.value_numeric,
            unit=candidate.unit,
            quote=quote,
            existing_ownership_sum=existing_ownership,
        )

        # Check 5: TEMPORAL_CONSISTENCY
        c5_passed, c5_detail = check_temporal_consistency(
            period=candidate.period,
            filing_date=filing_date,
            basis=candidate.basis,
        )

        # Check 6: CONFLICT_DETECTION
        c6_passed, c6_detail = check_conflict_detection(
            candidate_val=candidate.value_numeric,
            candidate_version_id=version_id,
            matching_existing_facts=list(matching_existing),
        )

        # 5. Severity Table & Status Decision Logic
        all_passed = c1_passed and c2_passed and c3_passed and c4_passed and c5_passed and c6_passed

        if all_passed:
            final_status = FactStatus.ACCEPTED
        elif not c6_passed:
            # Value divergence across document versions
            final_status = FactStatus.CONFLICT
        elif (
            not c1_passed
            or not c3_passed
            or (not c2_passed and c2_detail.get("reason") == "NEGATION_DETECTED")
            or (
                not c4_passed
                and c4_detail.get("reason") in ("PERCENTAGE_OUT_OF_BOUNDS", "NUMBER_NOT_IN_QUOTE")
            )
        ):
            # Hard failures
            final_status = FactStatus.REJECTED
        else:
            # Softer failures -> route to human review queue
            final_status = FactStatus.NEEDS_REVIEW

        # 6. Idempotent Fact Key
        fact_key = compute_fact_key(
            subject_entity_id=candidate.subject_entity_id,
            relation_type=candidate.relation_type,
            object_entity_id=candidate.object_entity_id,
            value_numeric=candidate.value_numeric,
            unit=candidate.unit,
            period=candidate.period,
            basis=candidate.basis,
        )

        # 7. Transactional Persistence
        fact = await self.val_repo.create_or_update_fact(
            fact_key=fact_key,
            version_id=version_id,
            relation_type=candidate.relation_type,
            subject_entity_id=candidate.subject_entity_id,
            object_entity_id=candidate.object_entity_id,
            value_numeric=candidate.value_numeric,
            unit=candidate.unit,
            period=candidate.period,
            basis=candidate.basis,
            status=final_status,
            candidate_id=candidate.candidate_id,
            extraction_run_id=candidate.run_id,
        )

        # Persist all 6 check validation results for explainability
        check_results = [
            ("ENTITY_EVIDENCE", c1_passed, c1_detail),
            ("RELATION_SUPPORT", c2_passed, c2_detail),
            ("TYPE_CONSTRAINT", c3_passed, c3_detail),
            ("NUMERIC_CONSISTENCY", c4_passed, c4_detail),
            ("TEMPORAL_CONSISTENCY", c5_passed, c5_detail),
            ("CONFLICT_DETECTION", c6_passed, c6_detail),
        ]
        for name, passed, detail in check_results:
            await self.val_repo.save_validation_result(
                fact_id=fact.fact_id,
                check_name=name,
                passed=passed,
                detail_json=detail,
            )

        # 8. If ACCEPTED: create evidence and outbox_event in the SAME transaction
        if final_status == FactStatus.ACCEPTED:
            evidence = await self.val_repo.create_evidence(
                version_id=version_id,
                page=candidate.evidence_page,
                quote=candidate.evidence_quote,
                bbox=candidate.evidence_bbox,
            )
            await self.val_repo.link_fact_evidence(fact.fact_id, evidence.evidence_id)

            await self.val_repo.create_outbox_event(
                event_type="FACT_ACCEPTED",
                payload={
                    "fact_id": fact.fact_id,
                    "subject_entity_id": fact.subject_entity_id,
                    "relation_type": fact.relation_type,
                    "object_entity_id": fact.object_entity_id,
                    "value_numeric": str(fact.value_numeric) if fact.value_numeric else None,
                    "unit": fact.unit,
                    "period": fact.period,
                    "basis": fact.basis,
                    "version_id": version_id,
                    "evidence_id": evidence.evidence_id,
                    "evidence_page": evidence.page,
                },
            )

        # Enforce Database Invariant: zero accepted facts without evidence
        unlinked_count = await self.val_repo.get_accepted_facts_without_evidence_count()
        if unlinked_count > 0:
            err_msg = f"INVARIANT VIOLATION: {unlinked_count} ACCEPTED facts without evidence!"
            raise RuntimeError(err_msg)

        return fact

    async def validate_version_candidates(
        self,
        candidates: Sequence[CandidateFact],
        version_id: str,
        filing_date: datetime | str | None = None,
    ) -> dict[str, Any]:
        """Validates all candidate facts for a filing version and returns aggregate counts."""
        stats = {
            "total_candidates": len(candidates),
            "accepted_count": 0,
            "rejected_count": 0,
            "conflict_count": 0,
            "needs_review_count": 0,
            "top_failing_checks": {},
        }

        for cand in candidates:
            fact = await self.validate_candidate_fact(
                candidate=cand,
                version_id=version_id,
                filing_date=filing_date,
            )
            if fact.status == FactStatus.ACCEPTED:
                stats["accepted_count"] += 1
            elif fact.status == FactStatus.REJECTED:
                stats["rejected_count"] += 1
            elif fact.status == FactStatus.CONFLICT:
                stats["conflict_count"] += 1
            elif fact.status == FactStatus.NEEDS_REVIEW:
                stats["needs_review_count"] += 1

        await self.val_repo.session.commit()
        return stats
