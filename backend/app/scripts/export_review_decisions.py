import argparse
import asyncio
import csv
from pathlib import Path

from app.db.session import async_session_factory
from app.repositories.review_repository import ReviewRepository


async def export_decisions(output_path: str) -> None:
    path = Path(output_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    async with async_session_factory() as session:
        repo = ReviewRepository(session)
        rows = await repo.get_all_decisions_for_export()

    if not rows:
        print("No review decisions found in database to export.")
        fieldnames = [
            "decision_id",
            "review_id",
            "item_type",
            "action",
            "editor",
            "note",
            "fact_id",
            "subject_entity_id",
            "relation_type",
            "object_entity_id",
            "value_numeric",
            "unit",
            "period",
            "decided_at",
        ]
        with open(path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
        print(f"Empty template CSV created at: {path}")
        return

    fieldnames = list(rows[0].keys())
    with open(path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Successfully exported {len(rows)} review decision records to: {path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export human review decisions to CSV for evaluation harness"
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default="../data/eval/review_decisions_export.csv",
        help="Destination path for CSV export",
    )
    args = parser.parse_args()
    asyncio.run(export_decisions(args.output))


if __name__ == "__main__":
    main()
