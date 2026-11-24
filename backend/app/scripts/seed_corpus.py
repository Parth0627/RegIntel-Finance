import argparse
import asyncio
import logging
from pathlib import Path

import aiofiles
import yaml
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.models.filings import FilingType
from app.services.m1_ingestion.registry_service import RegistryService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("regintel.seed")


async def seed_manifest(manifest_path: str, session: AsyncSession | None = None) -> dict[str, str]:
    """Reads corpus manifest and registers pilot filings idempotently into the database.
    Returns mapping of {filing_id: version_id}.
    """
    path = Path(manifest_path).resolve()
    if not path.exists():
        logger.error("Manifest file not found: %s", manifest_path)
        return {}

    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    companies = data.get("companies", [])
    registered_map: dict[str, str] = {}

    async def _process(active_session: AsyncSession) -> None:
        service = RegistryService(active_session)

        for comp in companies:
            comp_name = comp["name"]
            cin = comp.get("cin")
            isin = comp.get("isin")
            sector = comp.get("sector", "Renewable Energy")
            filings = comp.get("filings", [])

            logger.info("Processing company: %s (CIN: %s)", comp_name, cin)

            for filing in filings:
                filing_id = filing["id"]
                title = filing["title"]
                filing_type_str = filing["type"]
                source_url = filing["source_url"]
                rel_file_path = filing.get("file_path", "")
                version_label = filing.get("version_label", "v1")
                supersedes_filing_id = filing.get("supersedes_filing_id")

                supersedes_version_id = None
                if supersedes_filing_id:
                    supersedes_version_id = registered_map.get(supersedes_filing_id)

                file_path = (path.parent.parent / rel_file_path).resolve()
                if not file_path.exists() or not file_path.is_file():
                    logger.warning(
                        "File not found on disk: %s (Filing ID: %s). "
                        "Skipping registration until PDF is supplied.",
                        file_path,
                        filing_id,
                    )
                    continue

                async with aiofiles.open(file_path, "rb") as pdf_file:
                    content = await pdf_file.read()

                try:
                    summary, is_duplicate = await service.register_filing_bytes(
                        content=content,
                        company_name=comp_name,
                        filing_type=FilingType(filing_type_str),
                        title=title,
                        source_url=source_url,
                        cin=cin,
                        isin=isin,
                        sector=sector,
                        supersedes_version_id=supersedes_version_id,
                        version_label=version_label,
                    )
                    registered_map[filing_id] = summary.version_id
                    status_note = (
                        "duplicate (already registered)" if is_duplicate else "registered fresh"
                    )
                    logger.info(
                        "  -> Filing %s: %s (version_id: %s)",
                        filing_id,
                        status_note,
                        summary.version_id,
                    )
                except Exception as e:
                    logger.error("  -> Failed to register filing %s: %s", filing_id, e)

    if session is not None:
        await _process(session)
    else:
        async with async_session_factory() as new_session:
            await _process(new_session)

    logger.info(
        "Seeding complete. Total filings registered or verified: %d",
        len(registered_map),
    )
    return registered_map


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed pilot regulatory filings from manifest.")
    parser.add_argument(
        "--manifest",
        default="data/corpus_manifest.yaml",
        help="Path to corpus_manifest.yaml",
    )
    args = parser.parse_args()
    asyncio.run(seed_manifest(args.manifest))


if __name__ == "__main__":
    main()
