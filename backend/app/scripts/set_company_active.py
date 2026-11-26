"""Hide or restore registry companies (nothing is deleted).

A hidden company is left out of company search, Market Overview filing badges, chat company
matching and Compare filing figures. Its documents and facts stay in the database.

Usage (from backend/):
    PYTHONPATH=. python -m app.scripts.set_company_active --hide "Hyundai Motor India Limited" --reason "No valid annual report on file"
    PYTHONPATH=. python -m app.scripts.set_company_active --show "Hyundai Motor India Limited"
    PYTHONPATH=. python -m app.scripts.set_company_active --list
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.filings import Company


def set_active(session: Session, names: list[str], active: bool, reason: str | None = None) -> list[str]:
    """Sets the flag for each named company; returns names that were not found."""
    missing = []
    for name in names:
        comp = session.scalars(select(Company).where(func.lower(Company.canonical_name) == name.strip().lower())).first()
        if comp is None:
            missing.append(name)
            continue
        comp.is_active = active
        comp.inactive_reason = None if active else (reason or "Hidden")
    session.commit()
    return missing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hide", nargs="*", default=[])
    ap.add_argument("--show", nargs="*", default=[])
    ap.add_argument("--reason", default=None)
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    from app.db.session import sync_session_factory

    with sync_session_factory() as s:
        missing = []
        if args.hide:
            missing += set_active(s, args.hide, False, args.reason)
        if args.show:
            missing += set_active(s, args.show, True)
        for name in missing:
            print(f"NOT FOUND: {name}")
        if args.list or not (args.hide or args.show):
            for c in s.scalars(select(Company).order_by(Company.is_active.desc(), Company.canonical_name)):
                state = "active" if c.is_active else f"hidden ({c.inactive_reason})"
                print(f"{c.canonical_name:50} {state}")
        return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
