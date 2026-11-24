"""Idempotent loader for the canonical company registry (data/registry/companies.yaml)."""

import asyncio
import logging
from pathlib import Path
from uuid import uuid4

import yaml
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.models.entities import AliasStatus, Entity, EntityAlias, EntityStatus, EntityType
from app.models.filings import Company

logger = logging.getLogger("regintel.load_registry")


async def load_company_registry(
    session: AsyncSession,
    registry_path: Path | str | None = None,
) -> tuple[int, int]:
    """Loads all 20 canonical registry companies into the database idempotently.

    Returns:
        (created_count, updated_count)
    """
    if registry_path is None:
        registry_path = Path("data/registry/companies.yaml")
    else:
        registry_path = Path(registry_path)

    if not registry_path.exists():
        raise FileNotFoundError(f"Company registry manifest not found at {registry_path}")

    with open(registry_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    companies_data = data.get("companies", [])
    created_count = 0
    updated_count = 0

    for item in companies_data:
        c_name = item["canonical_name"].strip()
        c_cin = item.get("cin")
        c_isin = item.get("isin")
        sector_group = item.get("sector_group", "General")
        aliases = item.get("aliases", [])

        # Match existing company by CIN or exact canonical_name
        stmt = select(Company).where(
            (Company.cin == c_cin) if c_cin else (Company.canonical_name == c_name)
        )
        res = await session.execute(stmt)
        company = res.scalar_one_or_none()

        if not company:
            # Fallback check by name if cin didn't match or was null
            stmt_name = select(Company).where(Company.canonical_name == c_name)
            res_name = await session.execute(stmt_name)
            company = res_name.scalar_one_or_none()

        if not company:
            company = Company(
                company_id=str(uuid4()),
                canonical_name=c_name,
                cin=c_cin,
                isin=c_isin,
                sector=sector_group,
                sector_group=sector_group,
            )
            session.add(company)
            await session.flush()
            created_count += 1
            logger.info("Created registry company: %s (%s)", c_name, sector_group)
        else:
            updated = False
            if not company.sector_group or company.sector_group != sector_group:
                company.sector_group = sector_group
                company.sector = sector_group
                updated = True
            if c_cin and not company.cin:
                company.cin = c_cin
                updated = True
            if c_isin and not company.isin:
                company.isin = c_isin
                updated = True
            if updated:
                updated_count += 1
                logger.info("Updated registry company: %s", c_name)

        # Upsert corresponding Entity in entity resolution registry
        ent_stmt = select(Entity).where(
            (Entity.cin == c_cin) if c_cin else (Entity.canonical_name == c_name)
        )
        ent_res = await session.execute(ent_stmt)
        entity = ent_res.scalar_one_or_none()

        if not entity:
            entity = Entity(
                entity_id=str(uuid4()),
                canonical_name=c_name,
                entity_type=EntityType.COMPANY,
                cin=c_cin,
                isin=c_isin,
                status=EntityStatus.APPROVED,
            )
            session.add(entity)
            await session.flush()
        else:
            if c_cin and not entity.cin:
                entity.cin = c_cin
            if c_isin and not entity.isin:
                entity.isin = c_isin

        # Upsert aliases
        for alias_text in aliases:
            a_clean = alias_text.strip()
            if not a_clean:
                continue
            norm_alias = a_clean.lower()
            alias_stmt = select(EntityAlias).where(
                EntityAlias.entity_id == entity.entity_id,
                EntityAlias.normalized_alias == norm_alias,
            )
            alias_res = await session.execute(alias_stmt)
            if not alias_res.scalar_one_or_none():
                new_alias = EntityAlias(
                    alias_id=str(uuid4()),
                    entity_id=entity.entity_id,
                    alias_text=a_clean,
                    normalized_alias=norm_alias,
                    status=AliasStatus.APPROVED,
                )
                session.add(new_alias)

    await session.commit()
    logger.info(
        "Registry load complete: %d created, %d updated out of %d entries",
        created_count,
        updated_count,
        len(companies_data),
    )
    return created_count, updated_count


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    async with async_session_factory() as session:
        created, updated = await load_company_registry(session)
        print(f"Registry load completed: {created} created, {updated} updated.")


if __name__ == "__main__":
    asyncio.run(main())
