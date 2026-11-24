"""Bootstrap gold items from M1.7 human review decisions CSV export or database.

Usage:
    python eval/bootstrap_gold.py [--csv data/eval/review_decisions_export.csv] [--out eval/gold/bootstrapped_gold.jsonl]
"""

import argparse
import csv
import json
import uuid
from datetime import UTC, datetime
from pathlib import Path


def bootstrap_from_csv(csv_path: Path, out_path: Path) -> int:
    if not csv_path.exists():
        print(f"Notice: CSV file {csv_path} does not exist. Generating empty candidate template.")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.touch()
        return 0

    gold_items = []
    with open(csv_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("action") != "ACCEPT":
                continue

            rel_type = row.get("relation_type", "")
            is_relation = row.get("object_entity_id") is not None and row.get("object_entity_id") != ""
            val = row.get("value_numeric")
            val_float = float(val) if val and val != "None" else None

            item = {
                "gold_id": f"bootstrapped_{row.get('fact_id', str(uuid.uuid4()))[:8]}",
                "company": row.get("subject_mention") or "Unknown Company",
                "document_version": row.get("version_id", "v1.0"),
                "page": int(row.get("evidence_page", 1)) if row.get("evidence_page") else 1,
                "quote": row.get("evidence_quote") or "Verbatim evidence quote from filing",
                "type": "relation" if is_relation else "fact",
                "subject": row.get("subject_mention") or row.get("subject_entity_id", ""),
                "relation": rel_type,
                "object_or_value": row.get("object_mention") if is_relation else val_float,
                "unit": row.get("unit"),
                "period": row.get("period"),
                "basis": row.get("basis", "consolidated"),
                "section_path": row.get("section_path"),
                "annotator": row.get("editor") or "human_reviewer",
                "verified_at": row.get("decided_at") or datetime.now(UTC).isoformat(),
            }
            gold_items.append(item)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, mode="w", encoding="utf-8") as f:
        for item in gold_items:
            f.write(json.dumps(item) + "\n")

    print(f"Successfully bootstrapped {len(gold_items)} accepted review decisions into {out_path}")
    return len(gold_items)


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap gold annotations from review decisions")
    parser.add_argument(
        "--csv",
        type=Path,
        default=Path("data/eval/review_decisions_export.csv"),
        help="Input review decisions CSV",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("eval/gold/bootstrapped_gold.jsonl"),
        help="Output gold JSONL path",
    )
    args = parser.parse_args()
    bootstrap_from_csv(args.csv, args.out)


if __name__ == "__main__":
    main()
