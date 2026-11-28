"""Export every per-user table to a local JSON file and print row counts (AUTH-5).

Run before any migration that touches user data. Read-only: nothing in the database changes.
Works on SQLite and PostgreSQL (uses DATABASE_SYNC_URL).

Usage (from backend/):
    PYTHONPATH=. python -m app.scripts.backup_user_data [--counts-only] [--out DIR]
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, inspect, text

from app.core.config import get_settings

# Per-user tables, parents first
USER_TABLES = [
    "portfolio",
    "order",
    "ledger_entry",
    "holding",
    "order_decision_snapshot",
    "session_debrief",
    "chat_session",
    "chat_message",
    "ingestion_request",
]

# Column that says who owns a row (None: no owner column yet)
OWNER_COLUMN = {
    "ingestion_request": "requested_by_user_id",
}

REPO_ROOT = Path(__file__).resolve().parents[3]


def _json_default(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        return value.hex()
    return str(value)


def table_counts(conn) -> dict[str, dict[str, int]]:
    """Rows per table, split into owned and unowned where an owner column exists."""
    inspector = inspect(conn)
    existing = set(inspector.get_table_names())
    result: dict[str, dict[str, int]] = {}
    for table in USER_TABLES:
        if table not in existing:
            continue
        total = conn.execute(text(f'SELECT COUNT(*) FROM "{table}"')).scalar_one()
        row = {"total": int(total)}
        column = OWNER_COLUMN.get(table, "owner_user_id")
        if column in {c["name"] for c in inspector.get_columns(table)}:
            owned = conn.execute(text(f'SELECT COUNT(*) FROM "{table}" WHERE "{column}" IS NOT NULL')).scalar_one()
            row["owned"] = int(owned)
            row["no_owner"] = int(total) - int(owned)
        result[table] = row
    return result


def print_counts(counts: dict[str, dict[str, int]], title: str) -> None:
    print(title)
    print(f"  {'table':<26}{'total':>8}{'owned':>8}{'no owner':>10}")
    for table, row in counts.items():
        owned = row.get("owned")
        no_owner = row.get("no_owner")
        print(
            f"  {table:<26}{row['total']:>8}"
            f"{'' if owned is None else owned:>8}{'(no column)' if no_owner is None else no_owner:>10}"
        )


def export(out_dir: Path) -> Path:
    settings = get_settings()
    engine = create_engine(settings.DATABASE_SYNC_URL)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = out_dir / f"auth5-user-data-{stamp}.json"
    with engine.connect() as conn:
        counts = table_counts(conn)
        tables: dict[str, list[dict[str, Any]]] = {}
        for table in counts:
            rows = conn.execute(text(f'SELECT * FROM "{table}"')).mappings().all()
            tables[table] = [dict(r) for r in rows]
    payload = {"exported_at": stamp, "counts": counts, "tables": tables}
    path.write_text(json.dumps(payload, default=_json_default), encoding="utf-8")
    engine.dispose()
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up per-user tables to JSON and print counts.")
    parser.add_argument("--counts-only", action="store_true", help="Print counts without writing a file")
    parser.add_argument("--out", default=str(REPO_ROOT / "data" / "backups"), help="Output folder")
    args = parser.parse_args()

    engine = create_engine(get_settings().DATABASE_SYNC_URL)
    with engine.connect() as conn:
        print_counts(table_counts(conn), "Per-user tables:")
    engine.dispose()
    if not args.counts_only:
        path = export(Path(args.out))
        print(f"Backup written: {path}")


if __name__ == "__main__":
    main()
