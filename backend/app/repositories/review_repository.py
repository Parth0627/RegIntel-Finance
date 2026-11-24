import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import Entity
from app.models.review import ReviewAction, ReviewDecision, ReviewItem, ReviewItemType, ReviewStatus
from app.models.validation import Fact, ValidationResult


def utcnow() -> datetime:
    return datetime.now(UTC)


class ReviewRepository:
    """Repository handling database operations for human-in-the-loop review items and decisions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_review_item(
        self,
        item_type: ReviewItemType,
        reason_codes: list[str],
        priority: int = 2,
        fact_id: str | None = None,
        decision_id: str | None = None,
        company_id: str | None = None,
        version_id: str | None = None,
    ) -> ReviewItem:
        item = ReviewItem(
            review_id=str(uuid.uuid4()),
            item_type=item_type,
            fact_id=fact_id,
            decision_id=decision_id,
            company_id=company_id,
            version_id=version_id,
            reason_codes=reason_codes,
            priority=priority,
            status=ReviewStatus.OPEN,
            version=1,
            created_at=utcnow(),
        )
        self.session.add(item)
        await self.session.flush()
        return item

    async def get_review_item(self, review_id: str) -> ReviewItem | None:
        stmt = (
            select(ReviewItem)
            .where(ReviewItem.review_id == review_id)
            .options(
                selectinload(ReviewItem.decisions),
                selectinload(ReviewItem.fact).selectinload(Fact.evidence_items),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_review_items(
        self,
        status: ReviewStatus | None = None,
        item_type: ReviewItemType | None = None,
        company_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ReviewItem]:
        stmt = select(ReviewItem)
        if status:
            stmt = stmt.where(ReviewItem.status == status)
        if item_type:
            stmt = stmt.where(ReviewItem.item_type == item_type)
        if company_id:
            stmt = stmt.where(ReviewItem.company_id == company_id)

        stmt = (
            stmt.order_by(ReviewItem.priority.asc(), desc(ReviewItem.created_at))
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_review_counts(self, company_id: str | None = None) -> tuple[int, int, int]:
        """Returns (total, open_count, resolved_count)."""
        base_stmt = select(func.count(ReviewItem.review_id))
        if company_id:
            base_stmt = base_stmt.where(ReviewItem.company_id == company_id)

        total_res = await self.session.execute(base_stmt)
        total = total_res.scalar() or 0

        open_stmt = base_stmt.where(ReviewItem.status == ReviewStatus.OPEN)
        open_res = await self.session.execute(open_stmt)
        open_count = open_res.scalar() or 0

        resolved_stmt = base_stmt.where(ReviewItem.status == ReviewStatus.RESOLVED)
        resolved_res = await self.session.execute(resolved_stmt)
        resolved_count = resolved_res.scalar() or 0

        return total, open_count, resolved_count

    async def create_decision_record(
        self,
        review_id: str,
        action: ReviewAction,
        editor: str,
        note: str | None,
        before_json: dict[str, Any],
        after_json: dict[str, Any],
    ) -> ReviewDecision:
        decision = ReviewDecision(
            decision_id=str(uuid.uuid4()),
            review_id=review_id,
            action=action,
            editor=editor,
            note=note,
            before_json=before_json,
            after_json=after_json,
            decided_at=utcnow(),
        )
        self.session.add(decision)
        await self.session.flush()
        return decision

    async def get_validation_results_for_fact(self, fact_id: str) -> list[ValidationResult]:
        stmt = (
            select(ValidationResult)
            .where(ValidationResult.fact_id == fact_id)
            .order_by(ValidationResult.run_at.asc())
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_conflicts_for_fact(self, fact: Fact) -> list[Fact]:
        """Find other existing facts matching same subject, relation, object, period, basis."""
        stmt = (
            select(Fact)
            .where(
                Fact.fact_id != fact.fact_id,
                Fact.relation_type == fact.relation_type,
                Fact.period == fact.period,
                Fact.basis == fact.basis,
            )
            .options(selectinload(Fact.evidence_items))
        )
        if fact.subject_entity_id:
            stmt = stmt.where(Fact.subject_entity_id == fact.subject_entity_id)
        if fact.object_entity_id:
            stmt = stmt.where(Fact.object_entity_id == fact.object_entity_id)

        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_candidate_entities_for_review(self) -> list[Entity]:
        stmt = select(Entity).order_by(Entity.canonical_name.asc()).limit(20)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_all_decisions_for_export(self) -> list[dict[str, Any]]:
        """Fetch all decisions joined with review item and fact for evaluation CSV export."""
        stmt = (
            select(ReviewDecision, ReviewItem, Fact)
            .join(ReviewItem, ReviewDecision.review_id == ReviewItem.review_id)
            .outerjoin(Fact, ReviewItem.fact_id == Fact.fact_id)
            .order_by(ReviewDecision.decided_at.desc())
        )
        res = await self.session.execute(stmt)
        rows: list[dict[str, Any]] = []
        for dec, item, fact in res.all():
            rows.append(
                {
                    "decision_id": dec.decision_id,
                    "review_id": dec.review_id,
                    "item_type": item.item_type.value,
                    "action": dec.action.value,
                    "editor": dec.editor,
                    "note": dec.note or "",
                    "fact_id": fact.fact_id if fact else "",
                    "subject_entity_id": fact.subject_entity_id if fact else "",
                    "relation_type": fact.relation_type if fact else "",
                    "object_entity_id": fact.object_entity_id if fact else "",
                    "value_numeric": str(fact.value_numeric) if fact and fact.value_numeric else "",
                    "unit": fact.unit if fact else "",
                    "period": fact.period if fact else "",
                    "decided_at": dec.decided_at.isoformat(),
                }
            )
        return rows
