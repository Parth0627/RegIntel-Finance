"""Create the admin account and demo customer accounts (idempotent).

- Admin: from SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD (environment or .env). Skipped with a
  message when either is missing or the password fails the policy. An existing account with
  that email is promoted to ADMIN; its password is not changed.
- Demo customers: created with random passwords that are printed once to this console and
  never written to a file. Existing demo accounts are left alone unless --reset-demo-passwords
  is given.
- The seeded demo portfolios (legacy owner session "demo-session-user-primary") and every row
  under them (orders, ledger, holdings, snapshots, debriefs) are assigned to the first demo
  customer. All other rows without an owner stay legacy: see app/scripts/legacy_data.py.

All seeded accounts are verified.

Usage (from backend/):
    PYTHONPATH=. python -m app.scripts.seed_users [--reset-demo-passwords]
"""

from __future__ import annotations

import argparse
import secrets
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import sync_session_factory
from app.models.auth import User, UserRole
from app.services.auth import ownership, passwords

DEMO_USERS = [
    ("demo.investor@example.com", "Demo Investor"),
    ("demo.learner@example.com", "Demo Learner"),
]
DEMO_PORTFOLIO_OWNER = "demo-session-user-primary"


def _random_password() -> str:
    # 20 URL-safe characters: well above the policy minimum and never on a common list
    return secrets.token_urlsafe(15)


def seed(reset_demo_passwords: bool = False) -> None:
    settings = get_settings()
    now = datetime.now(UTC)
    session = sync_session_factory()
    try:
        # ---- admin
        email = (settings.SEED_ADMIN_EMAIL or "").strip().lower()
        password = settings.SEED_ADMIN_PASSWORD or ""
        if not email or not password:
            print("Admin: skipped (set SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD to create one).")
        else:
            existing = session.scalar(select(User).where(User.email == email))
            if existing:
                if existing.role != UserRole.ADMIN:
                    existing.role = UserRole.ADMIN
                    print(
                        f"Admin: {email} already existed; promoted to ADMIN (password unchanged)."
                    )
                else:
                    print(f"Admin: {email} already exists (unchanged).")
            else:
                try:
                    passwords.check_policy(password, email=email)
                except passwords.PasswordPolicyError as exc:
                    print(f"Admin: skipped, SEED_ADMIN_PASSWORD does not meet the policy: {exc}")
                else:
                    session.add(
                        User(
                            email=email,
                            display_name="Administrator",
                            password_hash=passwords.hash_password(password),
                            role=UserRole.ADMIN,
                            email_verified_at=now,
                            password_changed_at=now,
                        )
                    )
                    print(f"Admin: created {email}.")

        # ---- demo customers
        first_demo: User | None = None
        printed = []
        for demo_email, name in DEMO_USERS:
            user = session.scalar(select(User).where(User.email == demo_email))
            if user is None:
                pw = _random_password()
                user = User(
                    email=demo_email,
                    display_name=name,
                    password_hash=passwords.hash_password(pw),
                    role=UserRole.USER,
                    email_verified_at=now,
                    password_changed_at=now,
                )
                session.add(user)
                printed.append((demo_email, pw))
            elif reset_demo_passwords:
                pw = _random_password()
                user.password_hash = passwords.hash_password(pw)
                user.password_changed_at = now
                user.failed_login_count = 0
                user.locked_until = None
                printed.append((demo_email, pw))
            else:
                print(
                    f"Demo: {demo_email} already exists "
                    "(use --reset-demo-passwords for a new password)."
                )
            session.flush()
            first_demo = first_demo or user

        # ---- demo data owner: the seeded demo portfolios (and all their rows) go to the first
        # demo customer. There are no seeded demo chats; other old rows stay legacy (no owner).
        if first_demo is not None:
            moved = ownership.assign_portfolios(session, DEMO_PORTFOLIO_OWNER, first_demo.id)
            if moved.get("portfolio"):
                detail = ", ".join(f"{t} {n}" for t, n in moved.items())
                print(f"Demo portfolio data assigned to {first_demo.email}: {detail}.")

        session.commit()

        if printed:
            print("\nDemo sign-ins (shown once, not saved anywhere):")
            for demo_email, pw in printed:
                print(f"  {demo_email}  {pw}")
    finally:
        session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the admin and demo customer accounts.")
    parser.add_argument(
        "--reset-demo-passwords", action="store_true", help="Give demo accounts new passwords"
    )
    args = parser.parse_args()
    seed(reset_demo_passwords=args.reset_demo_passwords)


if __name__ == "__main__":
    main()
