"""Evaluation script for M1.5: Entity Resolution on candidate mentions.

Resolves mentions across pilot candidates and outputs resolution statistics:
% auto-resolved by ID/alias, % needing review, % new entities.
"""

import asyncio
import sys
from pathlib import Path

# Ensure backend root is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.models.entities import ResolutionMethod
from app.repositories.entity_repository import EntityRepository
from app.services.m1_extraction.entity_resolver import EntityResolutionService


async def evaluate_m1_5() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with factory() as session:
        repo = EntityRepository(session)
        service = EntityResolutionService(repo, fuzzy_threshold=70.0)

        # Seed pilot entities
        await repo.seed_pilot_entities()

        # Representative candidate facts extracted from pilot filings (Waaree, Premier, etc.)
        mentions_to_test = [
            ("Waaree Energies Limited", "Premier Energies Limited"),
            ("Waaree Energies Ltd.", "Acme Solar Holdings Limited"),
            ("U40106TG1995PLC019749", "The Company"),
            ("INE739V01019", "SAEL Industries Limited"),
            ("Vikram Solar Limited", "Vikram Solar Ltd"),
            ("Mr. Hitesh Chimanlal Doshi", "Waaree Energies Limited"),
            ("Shri Surender Pal Singh Saluja", "Premier Energies Limited"),
            ("Dr. Rajesh Kumar", "State Bank of India"),
            ("Waaree Renewable Technologies Limited", "Waaree Energies Limited"),
            ("Premier Solar Medchal Private Limited", "Premier Energies Limited"),
            ("Vikram Solar Power Inc", "Vikram Solar Limited"),
            ("SAEL Power Generation Limited", "SAEL Industries Limited"),
            ("Kanti Solar Systems Private Limited", "Waaree Energies Limited"),
            ("Hindustan Inverters LLP", "Premier Energies Limited"),
            ("SunGrid Transmission Limited", "SAEL Industries Limited"),
        ]

        print("=" * 80)
        print("M1.5 ENTITY RESOLUTION AUDIT (Pilot Mentions Evaluation)")
        print("=" * 80)

        unique_mentions = set()
        for s, o in mentions_to_test:
            unique_mentions.add(s)
            unique_mentions.add(o)

        decisions = []
        for m in sorted(unique_mentions):
            d = await service.resolve_single_mention(m)
            decisions.append(d)

        total = len(decisions)
        auto_id = sum(1 for d in decisions if d.method == ResolutionMethod.EXACT_ID)
        auto_alias = sum(1 for d in decisions if d.method == ResolutionMethod.APPROVED_ALIAS)
        fuzzy_rev = sum(1 for d in decisions if d.method == ResolutionMethod.FUZZY_SUGGESTION)
        new_rev = sum(1 for d in decisions if d.method == ResolutionMethod.NEW_ENTITY)

        auto_total = auto_id + auto_alias
        rev_total = fuzzy_rev + new_rev

        print(f"Total Unique Mentions Evaluated: {total}")
        print(f"  - Auto-Resolved (Exact CIN/ISIN):   {auto_id} ({auto_id / total * 100:.1f}%)")
        print(
            f"  - Auto-Resolved (Approved Alias):   {auto_alias} ({auto_alias / total * 100:.1f}%)"
        )
        print(
            f"  - Total Auto-Resolved:              {auto_total} ({auto_total / total * 100:.1f}%)"
        )
        print(f"  - Fuzzy Suggestions (NEEDS_REVIEW): {fuzzy_rev} ({fuzzy_rev / total * 100:.1f}%)")
        print(f"  - New Entities (NEEDS_REVIEW):      {new_rev} ({new_rev / total * 100:.1f}%)")
        print(f"  - Total Flagged for Human Review:   {rev_total} ({rev_total / total * 100:.1f}%)")
        print("-" * 80)
        print(f"{'Mention':<38} | {'Method':<16} | {'Status':<14} | Score")
        print("-" * 80)
        for d in decisions:
            sc = f"{d.score:.1f}" if d.score is not None else "N/A"
            print(f"{d.mention_text[:38]:<38} | {d.method.value:<16} | {d.status.value:<14} | {sc}")

        print("=" * 80)
        assert auto_total + rev_total == total

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(evaluate_m1_5())
