"""Admin-only maintenance for legacy per-user rows (rows with no owner) - AUTH-5.

Before accounts existed, portfolios and chats were keyed by a browser session id. Those rows
have owner_user_id NULL: no API route returns them, and this script is the only way to read
them. It runs on the server (it needs database access) and also requires the email of an
existing, verified ADMIN account.

Usage (from backend/):
    PYTHONPATH=. python -m app.scripts.legacy_data --admin-email ADMIN counts
    PYTHONPATH=. python -m app.scripts.legacy_data --admin-email ADMIN export [--out FILE]
    PYTHONPATH=. python -m app.scripts.legacy_data --admin-email ADMIN purge --yes
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select, text

from app.db.session import sync_session_factory
from app.models.auth import User, UserRole
from app.scripts.backup_user_data import REPO_ROOT, _json_default
from app.services.auth.ownership import OWNED_TABLES

# Legacy rows that purge removes, children first. Ingestion requests without a requester are
# admin data (the admin console lists them) and are left alone.
PURGE_ORDER = [
    "chat_message",
    "chat_session",
    "order_decision_snapshot",
    "session_debrief",
    "holding",
    "portfolio",  # orders and ledger rows go with their portfolio
    "ledger_entry",
    "order",
]


def _require_admin(session, email: str) -> None:
    user = session.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None or user.role != UserRole.ADMIN or user.email_verified_at is None:
        sys.exit("Refused: --admin-email must belong to an existing, verified ADMIN account.")


def legacy_counts(session) -> dict[str, int]:
    return {
        table: int(
            session.execute(text(f'SELECT COUNT(*) FROM "{table}" WHERE "{column}" IS NULL')).scalar_one()
        )
        for table, column in OWNED_TABLES.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Admin-only access to legacy rows with no owner.")
    parser.add_argument("--admin-email", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("counts")
    exp = sub.add_parser("export")
    exp.add_argument("--out", default=None)
    purge = sub.add_parser("purge")
    purge.add_argument("--yes", action="store_true", help="Confirm permanent deletion")
    args = parser.parse_args()

    session = sync_session_factory()
    try:
        _require_admin(session, args.admin_email)
        counts = legacy_counts(session)

        if args.command == "counts":
            for table, n in counts.items():
                print(f"  {table:<26}{n:>8}")
            return

        if args.command == "export":
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            out = Path(args.out or REPO_ROOT / "data" / "backups" / f"legacy-rows-{stamp}.json")
            out.parent.mkdir(parents=True, exist_ok=True)
            tables = {
                table: [
                    dict(r)
                    for r in session.execute(text(f'SELECT * FROM "{table}" WHERE "{column}" IS NULL')).mappings()
                ]
                for table, column in OWNED_TABLES.items()
            }
            out.write_text(json.dumps({"exported_at": stamp, "counts": counts, "tables": tables}, default=_json_default))
            print(f"Legacy rows exported: {out}")
            return

        if args.command == "purge":
            if not args.yes:
                sys.exit("Refused: purge deletes the rows above permanently. Export first, then add --yes.")
            for table in PURGE_ORDER:
                deleted = session.execute(text(f'DELETE FROM "{table}" WHERE owner_user_id IS NULL')).rowcount
                print(f"  deleted {deleted:>6} from {table}")
            session.commit()
    finally:
        session.close()


if __name__ == "__main__":
    main()
