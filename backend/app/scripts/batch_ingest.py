"""Batch Ingestion CLI Script for unattended corpus ingestion with resumable idempotency."""

import argparse
import asyncio
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.models.filings import FilingType
from app.scripts.load_company_registry import load_company_registry
from app.services.m1_ingestion.pipeline_service import IngestionPipelineService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("regintel.batch_ingest")


async def run_batch_ingest(
    manifest_path: Path | str,
    target_company: str | None = None,
    resume: bool = True,
    report_output_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Runs unattended batch ingestion across companies in the manifest."""
    manifest_p = Path(manifest_path)
    if not manifest_p.exists():
        raise FileNotFoundError(f"Corpus manifest not found at {manifest_p}")

    with open(manifest_p, encoding="utf-8") as f:
        manifest_data = yaml.safe_load(f)

    companies = manifest_data.get("companies", [])
    report_records: list[dict[str, Any]] = []

    async with async_session_factory() as session:
        # 1. Ensure company registry is primed in SQL
        logger.info("Verifying and priming company registry from data/registry/companies.yaml...")
        reg_path = Path("data/registry/companies.yaml")
        if reg_path.exists():
            await load_company_registry(session, reg_path)

        pipeline = IngestionPipelineService(session)

        for comp in companies:
            c_name = comp["name"]
            if target_company and target_company.strip():
                tc_lower = target_company.strip().lower()
                if (
                    tc_lower not in c_name.lower()
                    and (comp.get("cin") and tc_lower != comp.get("cin", "").lower())
                ):
                    continue

            logger.info("Processing company: %s", c_name)
            filings = comp.get("filings", [])

            if not filings:
                report_records.append(
                    {
                        "company_name": c_name,
                        "filing_id": "N/A",
                        "filing_type": "N/A",
                        "status": "NO_FILINGS_CONFIGURED",
                        "pages": 0,
                        "chunks": 0,
                        "candidates": 0,
                        "accepted": 0,
                        "needs_review": 0,
                        "failures": "No filings listed in manifest",
                        "time_taken": 0.0,
                    }
                )
                continue

            for f_info in filings:
                f_id = f_info.get("id", "filing")
                f_type_str = f_info.get("type", "DRHP")
                f_title = f_info.get("title")
                f_path_str = f_info.get("file_path", "")
                v_label = f_info.get("version_label", "v1")
                supersedes_id = f_info.get("supersedes_filing_id")

                if not f_path_str or not f_path_str.strip():
                    logger.warning(
                        "[SKIP] Missing filing PDF path for %s (%s). Skipping missing file.",
                        c_name,
                        f_id,
                    )
                    report_records.append(
                        {
                            "company_name": c_name,
                            "filing_id": f_id,
                            "filing_type": f_type_str,
                            "status": "SKIPPED_EMPTY_PATH",
                            "pages": 0,
                            "chunks": 0,
                            "candidates": 0,
                            "accepted": 0,
                            "needs_review": 0,
                            "failures": "File path not populated in manifest",
                            "time_taken": 0.0,
                        }
                    )
                    continue

                pdf_path = Path(f_path_str)
                if not pdf_path.exists():
                    logger.warning(
                        "[SKIP] File not found on disk at %s for %s (%s). Skipping.",
                        pdf_path,
                        c_name,
                        f_id,
                    )
                    report_records.append(
                        {
                            "company_name": c_name,
                            "filing_id": f_id,
                            "filing_type": f_type_str,
                            "status": "SKIPPED_NOT_FOUND",
                            "pages": 0,
                            "chunks": 0,
                            "candidates": 0,
                            "accepted": 0,
                            "needs_review": 0,
                            "failures": f"File not found: {pdf_path}",
                            "time_taken": 0.0,
                        }
                    )
                    continue

                # File exists on disk, run pipeline
                logger.info("Ingesting %s for %s from %s...", f_id, c_name, pdf_path)
                try:
                    content = pdf_path.read_bytes()
                    res = await pipeline.ingest_filing_bytes(
                        content=content,
                        company_id=c_name,
                        filing_type=f_type_str,
                        title=f_title or pdf_path.stem,
                        version_label=v_label,
                        supersedes_version_id=supersedes_id,
                        resume=resume,
                    )
                    stages = res.get("stages", {})
                    pages = stages.get("parse", {}).get("page_count", 0)
                    chunks = stages.get("chunk_index", {}).get("chunk_count", 0)
                    candidates = stages.get("extract", {}).get("candidate_count", 0)
                    val_st = stages.get("validate", {})
                    accepted = val_st.get("accepted_count", 0)
                    needs_review = val_st.get("needs_review_count", 0)
                    failures = res.get("error")

                    status = "FAILED" if failures else "COMPLETED"
                    report_records.append(
                        {
                            "company_name": c_name,
                            "filing_id": f_id,
                            "filing_type": f_type_str,
                            "status": status,
                            "pages": pages,
                            "chunks": chunks,
                            "candidates": candidates,
                            "accepted": accepted,
                            "needs_review": needs_review,
                            "failures": failures or "None",
                            "time_taken": res.get("time_taken_seconds", 0.0),
                        }
                    )
                except Exception as exc:
                    logger.error("Error ingesting %s for %s: %s", f_id, c_name, exc)
                    report_records.append(
                        {
                            "company_name": c_name,
                            "filing_id": f_id,
                            "filing_type": f_type_str,
                            "status": "FAILED",
                            "pages": 0,
                            "chunks": 0,
                            "candidates": 0,
                            "accepted": 0,
                            "needs_review": 0,
                            "failures": str(exc),
                            "time_taken": 0.0,
                        }
                    )

    # 4. Write docs/INGEST_REPORT.md
    write_ingest_report(report_records, report_output_path)
    return report_records


def write_ingest_report(
    records: list[dict[str, Any]],
    output_path: Path | str | None = None,
) -> None:
    """Generates an honest, unedited markdown ingestion report."""
    if output_path is None:
        output_path = Path("docs/INGEST_REPORT.md")
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    completed = sum(1 for r in records if r["status"] == "COMPLETED")
    skipped = sum(1 for r in records if "SKIPPED" in r["status"])
    failed = sum(1 for r in records if r["status"] == "FAILED")
    total_pages = sum(r["pages"] for r in records)
    total_chunks = sum(r["chunks"] for r in records)
    total_accepted = sum(r["accepted"] for r in records)
    total_needs_review = sum(r["needs_review"] for r in records)

    md = [
        "# RegIntel Finance: Batch Ingestion Report",
        f"- **Generated At**: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"- **Total Filings Processed**: {len(records)}",
        f"- **Completed**: {completed} | **Skipped (Empty/Missing)**: {skipped} | **Failed**: {failed}",
        f"- **Aggregate Counts**: {total_pages} Pages, {total_chunks} Chunks, {total_accepted} Accepted Facts, {total_needs_review} Needs Review",
        "",
        "## Summary Matrix",
        "",
        "| Company | Filing ID | Type | Status | Pages | Chunks | Candidates | Accepted | Needs Review | Time (s) | Error |",
        "|---|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|---|",
    ]

    for r in records:
        md.append(
            f"| {r['company_name']} | {r['filing_id']} | {r['filing_type']} | `{r['status']}` | "
            f"{r['pages']} | {r['chunks']} | {r['candidates']} | {r['accepted']} | "
            f"{r['needs_review']} | {r['time_taken']}s | {r['failures']} |"
        )

    md.extend([
        "",
        "## Notes",
        "1. Missing or unpopulated file paths are skipped with explicit warnings, allowing partial manifests.",
        "2. Resumable execution (`--resume`) ensures previously registered and parsed versions create 0 duplicate entities, chunks, or facts.",
        "3. Review items for ambiguous facts are queued to `/admin/review`.",
    ])

    output_path.write_text("\n".join(md), encoding="utf-8")
    logger.info("Batch ingest report written to %s", output_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch ingestion runner for RegIntel Finance")
    parser.add_argument("--manifest", default="data/corpus_manifest.yaml", help="Path to YAML manifest")
    parser.add_argument("--company", default=None, help="Optional company name or CIN filter")
    parser.add_argument("--resume", action="store_true", default=True, help="Resume past completed stages")
    parser.add_argument("--no-resume", dest="resume", action="store_false", help="Force re-run all stages")
    parser.add_argument("--report", default="docs/INGEST_REPORT.md", help="Path for report output")

    args = parser.parse_args()
    asyncio.run(
        run_batch_ingest(
            manifest_path=args.manifest,
            target_company=args.company,
            resume=args.resume,
            report_output_path=args.report,
        )
    )


if __name__ == "__main__":
    main()

