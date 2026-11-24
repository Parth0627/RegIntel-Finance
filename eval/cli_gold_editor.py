"""CLI helper to inspect, verify against source PDF pages, and append/edit gold items.

Usage:
    python eval/cli_gold_editor.py list [--file eval/gold/tuning_set.jsonl]
    python eval/cli_gold_editor.py add --file eval/gold/tuning_set.jsonl --company "Waaree Energies Limited" ...
"""

import argparse
import json
import uuid
from datetime import UTC, datetime
from pathlib import Path


def list_gold(file_path: Path) -> None:
    if not file_path.exists():
        print(f"Error: File {file_path} not found.")
        return

    count = 0
    with open(file_path, "r", encoding="utf-8") as f:
        print(f"\n--- Ground Truth Items in {file_path.name} ---")
        for line in f:
            if not line.strip():
                continue
            item = json.loads(line)
            count += 1
            print(
                f"[{count:02d}] {item['gold_id']} | {item['company']} | "
                f"P.{item['page']} | {item['relation']} -> {item['object_or_value']} "
                f"({item.get('period', 'N/A')})"
            )
            print(f"     Quote: \"{item['quote'][:80]}...\"")
    print(f"Total: {count} gold annotations.\n")


def add_gold(file_path: Path, item: dict) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(item) + "\n")
    print(f"Added gold annotation {item['gold_id']} to {file_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI Gold Annotation Editor")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: list
    list_parser = subparsers.add_parser("list", help="List all gold annotations in a file")
    list_parser.add_argument(
        "--file",
        "-f",
        type=Path,
        default=Path("eval/gold/tuning_set.jsonl"),
        help="Target JSONL file",
    )

    # Subcommand: add
    add_parser = subparsers.add_parser("add", help="Add a new gold annotation")
    add_parser.add_argument("--file", "-f", type=Path, default=Path("eval/gold/tuning_set.jsonl"))
    add_parser.add_argument("--company", required=True, help="Company canonical name")
    add_parser.add_argument("--doc", default="DRHP-2024 / v1.0", help="Document and version label")
    add_parser.add_argument("--page", type=int, required=True, help="Source page number")
    add_parser.add_argument("--quote", required=True, help="Verbatim evidence quote")
    add_parser.add_argument("--type", choices=["fact", "relation"], required=True)
    add_parser.add_argument("--subject", required=True, help="Subject entity")
    add_parser.add_argument("--relation", required=True, help="Relation or metric type")
    add_parser.add_argument("--value", required=True, help="Target value or object entity")
    add_parser.add_argument("--unit", default="INR Crore", help="Unit if numeric")
    add_parser.add_argument("--period", default="FY2024", help="Fiscal period")
    add_parser.add_argument("--basis", default="consolidated", help="Reporting basis")
    add_parser.add_argument("--section", default="Financial Statements", help="Section path")
    add_parser.add_argument("--annotator", default="analyst_cli", help="Annotator handle")

    args = parser.parse_args()

    if args.command == "list":
        list_gold(args.file)
    elif args.command == "add":
        val = args.value
        try:
            val = float(val)
        except ValueError:
            pass

        new_item = {
            "gold_id": f"gold_cli_{uuid.uuid4().hex[:8]}",
            "company": args.company,
            "document_version": args.doc,
            "page": args.page,
            "quote": args.quote,
            "type": args.type,
            "subject": args.subject,
            "relation": args.relation,
            "object_or_value": val,
            "unit": args.unit if args.type == "fact" else None,
            "period": args.period,
            "basis": args.basis,
            "section_path": args.section,
            "annotator": args.annotator,
            "verified_at": datetime.now(UTC).isoformat(),
        }
        add_gold(args.file, new_item)


if __name__ == "__main__":
    main()
