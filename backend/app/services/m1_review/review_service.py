from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.entities import Entity, EntityStatus, ResolutionDecision, ResolutionStatus
from app.models.filings import Company
from app.models.review import ReviewAction, ReviewItem, ReviewItemType, ReviewStatus
from app.models.validation import Fact, FactStatus
from app.repositories.entity_repository import EntityRepository
from app.repositories.review_repository import ReviewRepository
from app.repositories.validation_repository import ValidationRepository
from app.schemas.review import (
    CandidateEntitySuggestion,
    FactReviewDetail,
    ReviewDecisionRequest,
    ReviewDecisionResponse,
    ReviewItemDetail,
    ReviewItemListResponse,
    ReviewItemSummary,
    ValidationResultSummary,
)
from app.services.m1_validation.checks import check_type_constraint


def utcnow() -> datetime:
    return datetime.now(UTC)


def _make_json_safe(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, dict):
        return {k: _make_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_make_json_safe(v) for v in obj]
    return obj


class ReviewService:
    """Service handling human-in-the-loop review operations, optimistic locking,

    and atomic decision recording.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.review_repo = ReviewRepository(session)
        self.val_repo = ValidationRepository(session)
        self.entity_repo = EntityRepository(session)

    async def _display_fields(
        self, items: list[ReviewItem]
    ) -> tuple[dict[str, str], dict[str, str]]:
        """Company names and a one-line description of each fact, for the queue table."""
        company_ids = {it.company_id for it in items if it.company_id}
        fact_ids = [it.fact_id for it in items if it.fact_id]
        companies: dict[str, str] = {}
        if company_ids:
            rows = await self.session.execute(
                select(Company.company_id, Company.canonical_name).where(
                    Company.company_id.in_(company_ids)
                )
            )
            companies = dict(rows.all())
        facts: dict[str, Fact] = {}
        if fact_ids:
            facts = {
                f.fact_id: f
                for f in (
                    await self.session.execute(select(Fact).where(Fact.fact_id.in_(fact_ids)))
                ).scalars()
            }
        entity_ids = {
            e for f in facts.values() for e in (f.subject_entity_id, f.object_entity_id) if e
        }
        names: dict[str, str] = {}
        if entity_ids:
            rows = await self.session.execute(
                select(Entity.entity_id, Entity.canonical_name).where(
                    Entity.entity_id.in_(entity_ids)
                )
            )
            names = dict(rows.all())

        headlines: dict[str, str] = {}
        for it in items:
            f = facts.get(it.fact_id or "")
            if f is None:
                if it.item_type == ReviewItemType.ENTITY_MATCH:
                    headlines[it.review_id] = "Entity match to confirm"
                elif it.item_type == ReviewItemType.CONFLICT:
                    headlines[it.review_id] = "Conflicting values between filing versions"
                continue
            relation = f.relation_type.replace("_", " ").lower()
            if f.value_numeric is not None:
                unit = f" {f.unit}" if f.unit else ""
                period = f" ({f.period})" if f.period else ""
                headlines[it.review_id] = (
                    f"{relation.capitalize()}{period}: {f.value_numeric:,.2f}{unit}"
                )
            else:
                subj = names.get(f.subject_entity_id or "", "?")
                obj = names.get(f.object_entity_id or "", "?")
                headlines[it.review_id] = f"{subj} — {relation} — {obj}"
        return companies, headlines

    async def list_items(
        self,
        status: ReviewStatus | None = None,
        item_type: ReviewItemType | None = None,
        company_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> ReviewItemListResponse:
        """Retrieves paginated review queue items with overall progress metrics."""
        items = await self.review_repo.list_review_items(
            status=status,
            item_type=item_type,
            company_id=company_id,
            limit=limit,
            offset=offset,
        )
        total, open_count, resolved_count = await self.review_repo.get_review_counts(company_id)

        progress = 0.0
        if total > 0:
            progress = round((resolved_count / total) * 100, 1)

        company_names, headlines = await self._display_fields(items)
        summaries = [
            ReviewItemSummary(
                company_name=company_names.get(it.company_id or ""),
                headline=headlines.get(it.review_id),
                review_id=it.review_id,
                item_type=it.item_type,
                fact_id=it.fact_id,
                decision_id=it.decision_id,
                company_id=it.company_id,
                version_id=it.version_id,
                reason_codes=it.reason_codes,
                priority=it.priority,
                status=it.status,
                version=it.version,
                assigned_to=it.assigned_to,
                created_at=it.created_at,
                resolved_at=it.resolved_at,
            )
            for it in items
        ]

        return ReviewItemListResponse(
            items=summaries,
            total=total,
            open_count=open_count,
            resolved_count=resolved_count,
            progress_percentage=progress,
        )

    async def get_item_detail(self, review_id: str) -> ReviewItemDetail:
        """Retrieves full detail of a review item including evidence and checks."""
        item = await self.review_repo.get_review_item(review_id)
        if not item:
            raise NotFoundError(f"Review item {review_id} not found", code="REVIEW_ITEM_NOT_FOUND")

        fact_detail: FactReviewDetail | None = None
        validation_results: list[ValidationResultSummary] = []
        conflicts_detail: list[FactReviewDetail] = []

        if item.fact:
            f = item.fact
            evidence = f.evidence_items[0] if f.evidence_items else None

            # Entity names if resolved
            sub_name: str | None = None
            obj_name: str | None = None
            if f.subject_entity_id:
                sub_ent = await self.entity_repo.get_entity_by_id(f.subject_entity_id)
                if sub_ent:
                    sub_name = sub_ent.canonical_name
            if f.object_entity_id:
                obj_ent = await self.entity_repo.get_entity_by_id(f.object_entity_id)
                if obj_ent:
                    obj_name = obj_ent.canonical_name

            fact_detail = FactReviewDetail(
                fact_id=f.fact_id,
                subject_mention=sub_name or "Unknown Subject",
                subject_entity_id=f.subject_entity_id,
                subject_entity_name=sub_name,
                relation_type=f.relation_type,
                object_mention=obj_name or "Unknown Object",
                object_entity_id=f.object_entity_id,
                object_entity_name=obj_name,
                value_numeric=f.value_numeric,
                unit=f.unit,
                period=f.period,
                basis=f.basis,
                status=f.status.value,
                evidence_id=evidence.evidence_id if evidence else None,
                evidence_quote=evidence.quote if evidence else None,
                evidence_page=evidence.page if evidence else None,
                evidence_bbox=evidence.bbox if evidence else None,
                version_id=evidence.version_id if evidence else item.version_id,
            )

            # Validation check results
            v_results = await self.review_repo.get_validation_results_for_fact(f.fact_id)
            validation_results = [
                ValidationResultSummary(
                    check_name=vr.check_name,
                    passed=vr.passed,
                    detail_json=vr.detail_json,
                    run_at=vr.run_at,
                )
                for vr in v_results
            ]

            # Find existing conflicts if conflict item
            if item.item_type == ReviewItemType.CONFLICT:
                conflicts = await self.review_repo.get_conflicts_for_fact(f)
                for cf in conflicts:
                    cf_ev = cf.evidence_items[0] if cf.evidence_items else None
                    conflicts_detail.append(
                        FactReviewDetail(
                            fact_id=cf.fact_id,
                            subject_mention=sub_name,
                            subject_entity_id=cf.subject_entity_id,
                            subject_entity_name=sub_name,
                            relation_type=cf.relation_type,
                            object_mention=obj_name,
                            object_entity_id=cf.object_entity_id,
                            object_entity_name=obj_name,
                            value_numeric=cf.value_numeric,
                            unit=cf.unit,
                            period=cf.period,
                            basis=cf.basis,
                            status=cf.status.value,
                            evidence_id=cf_ev.evidence_id if cf_ev else None,
                            evidence_quote=cf_ev.quote if cf_ev else None,
                            evidence_page=cf_ev.page if cf_ev else None,
                            evidence_bbox=cf_ev.bbox if cf_ev else None,
                            version_id=cf_ev.version_id if cf_ev else None,
                        )
                    )

        # Candidate entities for entity matches
        candidate_entities: list[CandidateEntitySuggestion] = []
        entities = await self.review_repo.get_candidate_entities_for_review()
        for e in entities:
            candidate_entities.append(
                CandidateEntitySuggestion(
                    entity_id=e.entity_id,
                    canonical_name=e.canonical_name,
                    cin=e.cin,
                    entity_type=e.entity_type.value,
                    score=1.0 if e.status == EntityStatus.APPROVED else 0.8,
                )
            )

        summary = ReviewItemSummary(
            review_id=item.review_id,
            item_type=item.item_type,
            fact_id=item.fact_id,
            decision_id=item.decision_id,
            company_id=item.company_id,
            version_id=item.version_id,
            reason_codes=item.reason_codes,
            priority=item.priority,
            status=item.status,
            version=item.version,
            assigned_to=item.assigned_to,
            created_at=item.created_at,
            resolved_at=item.resolved_at,
        )

        return ReviewItemDetail(
            item=summary,
            fact=fact_detail,
            validation_results=validation_results,
            candidate_entities=candidate_entities,
            existing_conflicts=conflicts_detail,
        )

    async def submit_decision(
        self,
        review_id: str,
        request: ReviewDecisionRequest,
    ) -> ReviewDecisionResponse:
        """Applies a human review decision with strict optimistic locking and atomicity."""
        item = await self.review_repo.get_review_item(review_id)
        if not item:
            raise NotFoundError(f"Review item {review_id} not found", code="REVIEW_ITEM_NOT_FOUND")

        # 1. Optimistic Locking & Double-Submit Guard
        if item.status == ReviewStatus.RESOLVED:
            raise ConflictError(
                f"Review item {review_id} has already been resolved",
                code="ALREADY_RESOLVED",
            )
        if item.version != request.expected_version:
            raise ConflictError(
                f"Stale review version conflict. Expected version {request.expected_version}, "
                f"but found version {item.version}",
                code="STALE_VERSION_CONFLICT",
            )

        fact = item.fact
        before_state: dict[str, Any] = {
            "item_status": item.status.value,
            "item_version": item.version,
            "fact_id": fact.fact_id if fact else None,
            "fact_status": fact.status.value if fact else None,
        }
        after_state: dict[str, Any] = {
            "action": request.action.value,
            "editor": request.editor,
            "note": request.note,
        }

        # 2. Action Handling
        if request.action == ReviewAction.ACCEPT:
            if not fact:
                raise ValidationError("No fact associated with review item to accept")
            await self._validate_and_accept_fact(fact)
            after_state["fact_status"] = FactStatus.ACCEPTED.value

        elif request.action == ReviewAction.REJECT:
            if fact:
                fact.status = FactStatus.REJECTED
                after_state["fact_status"] = FactStatus.REJECTED.value

        elif request.action == ReviewAction.EDIT_AND_ACCEPT:
            if not fact:
                raise ValidationError("No fact associated with review item to edit")
            await self._edit_and_accept_fact(fact, request)
            after_state["fact_status"] = FactStatus.ACCEPTED.value
            after_state["edited_fields"] = (
                request.edited_fields.model_dump() if request.edited_fields else {}
            )

        elif request.action == ReviewAction.MERGE_ENTITY:
            if not request.target_entity_id:
                raise ValidationError("target_entity_id is required for MERGE_ENTITY")
            source_id = request.source_entity_id or (fact.subject_entity_id if fact else None)
            if not source_id:
                raise ValidationError("No candidate entity found on fact to merge")
            await self.entity_repo.merge_entities(
                source_entity_id=source_id,
                target_entity_id=request.target_entity_id,
                decided_by=request.editor,
            )
            if fact:
                if fact.object_entity_id == source_id:
                    fact.object_entity_id = request.target_entity_id
                if fact.subject_entity_id == source_id:
                    fact.subject_entity_id = request.target_entity_id
            after_state["merged_entity"] = {
                "source_id": source_id,
                "target_id": request.target_entity_id,
            }

        elif request.action == ReviewAction.APPROVE_ALIAS:
            if item.decision_id:
                dec = await self.entity_repo.get_decision(item.decision_id)
                if dec and dec.candidate_entity_id:
                    alias = await self.entity_repo.get_alias_by_text(dec.mention_text)
                    if alias:
                        await self.entity_repo.approve_alias(alias.alias_id)
            after_state["alias_approved"] = True

        elif request.action == ReviewAction.REJECT_ALIAS:
            if item.decision_id:
                dec = await self.entity_repo.get_decision(item.decision_id)
                if dec:
                    alias = await self.entity_repo.get_alias_by_text(dec.mention_text)
                    if alias:
                        await self.entity_repo.reject_alias(alias.alias_id)
            after_state["alias_rejected"] = True

        elif request.action == ReviewAction.PICK_CONFLICT_WINNER:
            if not request.winner_fact_id:
                raise ValidationError("winner_fact_id is required for PICK_CONFLICT_WINNER")
            winner_fact = await self.val_repo.get_fact_by_id(request.winner_fact_id)
            if not winner_fact:
                raise NotFoundError(f"Fact {request.winner_fact_id} not found")
            await self._validate_and_accept_fact(winner_fact)
            if fact and fact.fact_id != request.winner_fact_id:
                fact.status = FactStatus.REJECTED
            after_state["winner_fact_id"] = request.winner_fact_id

        elif request.action == ReviewAction.KEEP_BOTH:
            if fact:
                await self._validate_and_accept_fact(fact)
            conflicts = await self.review_repo.get_conflicts_for_fact(fact) if fact else []
            for cf in conflicts:
                await self._validate_and_accept_fact(cf)
            after_state["kept_both"] = True

        # 3. Write Immutable Review Decision Record
        decision = await self.review_repo.create_decision_record(
            review_id=review_id,
            action=request.action,
            editor=request.editor,
            note=request.note,
            before_json=_make_json_safe(before_state),
            after_json=_make_json_safe(after_state),
        )

        # 4. Resolve Review Item & Increment Version
        item.status = ReviewStatus.RESOLVED
        item.resolved_at = utcnow()
        item.version += 1
        await self.session.flush()

        return ReviewDecisionResponse(
            decision_id=decision.decision_id,
            review_id=review_id,
            action=decision.action,
            editor=decision.editor,
            decided_at=decision.decided_at,
            item_status=item.status,
            fact_status=fact.status.value if fact else None,
            new_version=item.version,
        )

    async def _validate_and_accept_fact(self, fact: Fact) -> None:
        """Enforces hard invariants (evidence resolves & type constraint) before accepting fact."""
        # Hard Check 1: Evidence Resolves (Fact cannot be evidence-less)
        if not fact.evidence_items:
            raise ValidationError(
                f"A human cannot accept an evidence-less fact ({fact.fact_id} has no evidence)",
                code="ACCEPT_WITHOUT_EVIDENCE_FORBIDDEN",
            )
        first_ev = fact.evidence_items[0]
        if not first_ev.quote or not first_ev.quote.strip() or first_ev.page is None:
            raise ValidationError(
                f"Evidence does not resolve to a valid page and quote for Fact {fact.fact_id}",
                code="ACCEPT_WITHOUT_EVIDENCE_FORBIDDEN",
            )

        # Hard Check 2: Type Constraint
        if fact.subject_entity_id and fact.object_entity_id:
            sub = await self.entity_repo.get_entity_by_id(fact.subject_entity_id)
            obj = await self.entity_repo.get_entity_by_id(fact.object_entity_id)
            if sub and obj:
                passed, detail = check_type_constraint(
                    subject_type=sub.entity_type,
                    relation_type=fact.relation_type,
                    object_type=obj.entity_type,
                )
                if not passed:
                    raise ValidationError(
                        f"Cannot accept fact violating domain ontology type constraint: "
                        f"{detail.get('reason')}",
                        code="TYPE_CONSTRAINT_VIOLATION",
                    )

        # Set status to ACCEPTED
        fact.status = FactStatus.ACCEPTED

        # Enforce DB invariant
        unlinked = await self.val_repo.get_accepted_facts_without_evidence_count()
        if unlinked > 0:
            raise ValidationError(
                f"Database invariant violated: {unlinked} accepted facts lack evidence",
                code="INVARIANT_VIOLATION",
            )

        # Atomic Outbox Event in the same transaction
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
                "status": FactStatus.ACCEPTED.value,
                "accepted_via": "HUMAN_REVIEW",
            },
        )

    async def _edit_and_accept_fact(
        self,
        fact: Fact,
        request: ReviewDecisionRequest,
    ) -> None:
        """Applies edits and re-runs deterministic validation checks before acceptance."""
        if request.edited_fields:
            fields = request.edited_fields
            if fields.subject_entity_id is not None:
                fact.subject_entity_id = fields.subject_entity_id
            if fields.object_entity_id is not None:
                fact.object_entity_id = fields.object_entity_id
            if fields.relation_type is not None:
                fact.relation_type = fields.relation_type
            if fields.value_numeric is not None:
                fact.value_numeric = fields.value_numeric
            if fields.unit is not None:
                fact.unit = fields.unit
            if fields.period is not None:
                fact.period = fields.period
            if fields.basis is not None:
                fact.basis = fields.basis

        # Validate and accept modified fact
        await self._validate_and_accept_fact(fact)

    async def sync_queue_from_unvalidated(self) -> int:
        """Scans unvalidated/conflict facts and entity reviews, creating review items."""
        created_count = 0

        # 1. Facts with NEEDS_REVIEW or CONFLICT
        facts_stmt = select(Fact).where(
            Fact.status.in_([FactStatus.NEEDS_REVIEW, FactStatus.CONFLICT])
        )
        res = await self.session.execute(facts_stmt)
        facts = list(res.scalars().all())

        for f in facts:
            existing_stmt = select(ReviewItem).where(ReviewItem.fact_id == f.fact_id)
            existing = (await self.session.execute(existing_stmt)).scalar_one_or_none()
            if not existing:
                itype = (
                    ReviewItemType.CONFLICT
                    if f.status == FactStatus.CONFLICT
                    else ReviewItemType.FACT
                )
                reasons = (
                    ["CONFLICT_DETECTED"]
                    if f.status == FactStatus.CONFLICT
                    else ["VALIDATION_NEEDS_REVIEW"]
                )
                await self.review_repo.create_review_item(
                    item_type=itype,
                    reason_codes=reasons,
                    priority=1 if itype == ReviewItemType.CONFLICT else 2,
                    fact_id=f.fact_id,
                )
                created_count += 1

        # 2. Resolution Decisions with NEEDS_REVIEW
        dec_stmt = select(ResolutionDecision).where(
            ResolutionDecision.status == ResolutionStatus.NEEDS_REVIEW
        )
        dec_res = await self.session.execute(dec_stmt)
        decisions = list(dec_res.scalars().all())

        for d in decisions:
            existing_stmt = select(ReviewItem).where(ReviewItem.decision_id == d.decision_id)
            existing = (await self.session.execute(existing_stmt)).scalar_one_or_none()
            if not existing:
                await self.review_repo.create_review_item(
                    item_type=ReviewItemType.ENTITY_MATCH,
                    reason_codes=["AMBIGUOUS_ENTITY_MATCH"],
                    priority=2,
                    decision_id=d.decision_id,
                )
                created_count += 1

        return created_count
