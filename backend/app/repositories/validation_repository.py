"""Validation Repository for transactional database operations on facts and evidence."""

import hashlib
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.extraction import CandidateFact
from app.models.validation import (
    Evidence,
    Fact,
    FactEvidence,
    FactStatus,
    OutboxEvent,
    OutboxStatus,
    ValidationResult,
)


def compute_fact_key(
    subject_entity_id: str | None,
    relation_type: str,
    object_entity_id: str | None,
    value_numeric: Decimal | None,
    unit: str | None,
    period: str | None,
    basis: str | None,
) -> str:
    """Computes a deterministic SHA-256 fact key for deduplication and idempotency."""
    val_str = str(value_numeric) if value_numeric is not None else ""
    raw = (
        f"{subject_entity_id or ''}|{relation_type}|{object_entity_id or ''}|"
        f"{val_str}|{unit or ''}|{period or ''}|{basis or ''}"
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ValidationRepository:
    """Manages facts, evidence binding, validation results, and outbox events."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_fact_by_id(self, fact_id: str) -> Fact | None:
        stmt = (
            select(Fact)
            .options(
                selectinload(Fact.validation_results),
                selectinload(Fact.evidence_items),
            )
            .where(Fact.fact_id == fact_id)
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_candidates_by_version(self, version_id: str) -> Sequence[CandidateFact]:
        """Fetches all candidate facts produced for a document version."""
        from app.models.extraction import ExtractionRun

        stmt = (
            select(CandidateFact)
            .join(ExtractionRun, CandidateFact.run_id == ExtractionRun.run_id)
            .where(ExtractionRun.version_id == version_id)
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def get_fact_by_key_and_version(self, fact_key: str, version_id: str) -> Fact | None:
        stmt = (
            select(Fact)
            .options(
                selectinload(Fact.validation_results),
                selectinload(Fact.evidence_items),
            )
            .where(Fact.fact_key == fact_key, Fact.version_id == version_id)
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_facts_for_conflict_check(
        self,
        subject_entity_id: str | None,
        relation_type: str,
        object_entity_id: str | None,
        period: str | None,
        basis: str | None,
    ) -> Sequence[Fact]:
        """Finds previously recorded facts matching subject, relation, object, and period."""
        stmt = select(Fact).where(
            Fact.subject_entity_id == subject_entity_id,
            Fact.relation_type == relation_type,
            Fact.object_entity_id == object_entity_id,
            Fact.period == period,
            Fact.status.in_([FactStatus.ACCEPTED, FactStatus.CONFLICT, FactStatus.NEEDS_REVIEW]),
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def get_ownership_sum(self, object_entity_id: str | None, period: str | None) -> Decimal:
        """Sums accepted ownership percentages for an entity in a given period."""
        if not object_entity_id:
            return Decimal("0")
        stmt = select(func.coalesce(func.sum(Fact.value_numeric), 0)).where(
            Fact.object_entity_id == object_entity_id,
            Fact.relation_type.in_(["OWNS", "SUBSIDIARY_OF"]),
            Fact.unit == "%",
            Fact.period == period,
            Fact.status == FactStatus.ACCEPTED,
        )
        res = await self.session.execute(stmt)
        val = res.scalar_one()
        return Decimal(str(val))

    async def create_or_update_fact(
        self,
        fact_key: str,
        version_id: str,
        relation_type: str,
        subject_entity_id: str | None,
        object_entity_id: str | None,
        value_numeric: Decimal | None,
        unit: str | None,
        period: str | None,
        basis: str | None,
        status: FactStatus,
        candidate_id: str | None = None,
        extraction_run_id: str | None = None,
        fact_id: str | None = None,
    ) -> Fact:
        """Idempotently creates or updates a fact."""
        existing = await self.get_fact_by_key_and_version(fact_key, version_id)
        if existing:
            existing.status = status
            existing.updated_at = datetime.now(UTC)
            await self.session.flush()
            return existing

        fact = Fact(
            fact_id=fact_id or str(uuid.uuid4()),
            fact_key=fact_key,
            version_id=version_id,
            relation_type=relation_type,
            subject_entity_id=subject_entity_id,
            object_entity_id=object_entity_id,
            value_numeric=value_numeric,
            unit=unit,
            period=period,
            basis=basis,
            status=status,
            candidate_id=candidate_id,
            extraction_run_id=extraction_run_id,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        self.session.add(fact)
        await self.session.flush()
        return fact

    async def create_evidence(
        self,
        version_id: str,
        page: int,
        quote: str,
        bbox: dict | None = None,
        section_path: str | None = None,
        table_id: str | None = None,
        cell_ref: str | None = None,
        evidence_id: str | None = None,
    ) -> Evidence:
        """Persists a grounded evidence row."""
        ev = Evidence(
            evidence_id=evidence_id or str(uuid.uuid4()),
            version_id=version_id,
            page=page,
            quote=quote,
            bbox=bbox,
            section_path=section_path,
            table_id=table_id,
            cell_ref=cell_ref,
            created_at=datetime.now(UTC),
        )
        self.session.add(ev)
        await self.session.flush()
        return ev

    async def link_fact_evidence(self, fact_id: str, evidence_id: str) -> FactEvidence:
        """Links a fact to an evidence row."""
        link = FactEvidence(fact_id=fact_id, evidence_id=evidence_id)
        self.session.add(link)
        await self.session.flush()
        return link

    async def create_fact_with_evidence(
        self,
        relation_type: str,
        version_id: str,
        page: int,
        quote: str,
        subject_entity_id: str | None = None,
        object_entity_id: str | None = None,
        value_numeric: Decimal | None = None,
        unit: str | None = None,
        period: str | None = None,
        basis: str | None = None,
        status: FactStatus = FactStatus.CANDIDATE,
        bbox: list | dict | None = None,
        section_path: str | None = None,
    ) -> tuple[Fact, Evidence]:
        """Convenience method creating a fact, evidence, and link atomically."""
        fact_key = compute_fact_key(
            subject_entity_id=subject_entity_id,
            relation_type=relation_type,
            object_entity_id=object_entity_id,
            value_numeric=value_numeric,
            unit=unit,
            period=period,
            basis=basis,
        )
        fact = await self.create_or_update_fact(
            fact_key=fact_key,
            version_id=version_id,
            relation_type=relation_type,
            subject_entity_id=subject_entity_id,
            object_entity_id=object_entity_id,
            value_numeric=value_numeric,
            unit=unit,
            period=period,
            basis=basis,
            status=status,
        )
        ev = await self.create_evidence(
            version_id=version_id,
            page=page,
            quote=quote,
            bbox=bbox,
            section_path=section_path,
        )
        await self.link_fact_evidence(fact.fact_id, ev.evidence_id)
        return fact, ev

    async def save_validation_result(
        self,
        fact_id: str,
        check_name: str,
        passed: bool,
        detail_json: dict | None,
        result_id: str | None = None,
    ) -> ValidationResult:
        """Records the outcome of a deterministic check for explainability."""
        vr = ValidationResult(
            result_id=result_id or str(uuid.uuid4()),
            fact_id=fact_id,
            check_name=check_name,
            passed=passed,
            detail_json=detail_json,
            run_at=datetime.now(UTC),
        )
        self.session.add(vr)
        await self.session.flush()
        return vr

    async def create_outbox_event(
        self,
        event_type: str,
        payload: dict,
        event_id: str | None = None,
    ) -> OutboxEvent:
        """Writes an outbox event in the same transaction."""
        ev = OutboxEvent(
            event_id=event_id or str(uuid.uuid4()),
            event_type=event_type,
            payload=payload,
            status=OutboxStatus.PENDING,
            created_at=datetime.now(UTC),
        )
        self.session.add(ev)
        await self.session.flush()
        return ev

    async def get_pending_outbox_events(self) -> Sequence[OutboxEvent]:
        """Fetches pending transactional outbox events."""
        stmt = select(OutboxEvent).where(OutboxEvent.status == OutboxStatus.PENDING)
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def get_accepted_facts_without_evidence_count(self) -> int:
        """Checks the database invariant: count of ACCEPTED facts without evidence must be 0."""
        # Check: ACCEPTED facts with no entry in fact_evidence
        subq = select(FactEvidence.fact_id).scalar_subquery()
        stmt = select(func.count(Fact.fact_id)).where(
            Fact.status == FactStatus.ACCEPTED,
            ~Fact.fact_id.in_(subq),
        )
        res = await self.session.execute(stmt)
        return int(res.scalar_one())
