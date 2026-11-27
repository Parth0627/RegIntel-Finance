"""Owner columns for user data, and removal of an empty leftover batch table.

- portfolio.owner_user_id, chat_session.owner_user_id: the signed-in owner. Existing rows keep
  NULL (legacy guest data, visible to no one); scripts/seed_users.py assigns the seeded demo
  portfolio to a demo user.
- ingestion_request.requested_by_user_id: who asked (SET NULL when the account is deleted).
- _alembic_tmp_portfolio: an empty table left behind by an interrupted SQLite batch operation.
  It is dropped only if it exists and is empty; downgrade does not recreate it.

Revision ID: 0022_owner_columns
Revises: 0021_auth_tables
Create Date: 2026-11-27 11:05:00.000000

"""

import re
from collections.abc import Sequence
from contextlib import contextmanager

import sqlalchemy as sa

from alembic import op

revision: str = "0022_owner_columns"
down_revision: str | None = "0021_auth_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


@contextmanager
def _sqlite_rebuild_guard(tables: Sequence[str]):
    """SQLite rebuilds a table to add a foreign key. Two safety steps around that rebuild:

    - Foreign keys must be OFF, otherwise dropping the old table would cascade-delete its
      children (orders, ledger, holdings). Alembic's connection leaves them off; stop if not.
    - Triggers on other tables that refer to a rebuilt table (the ledger delete trigger refers
      to portfolio) block the drop. They are removed for the rebuild and recreated unchanged.
    """
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        yield
        return
    if bind.execute(sa.text("PRAGMA foreign_keys")).scalar():
        raise RuntimeError(
            "Foreign keys are ON for the migration connection; refusing to rebuild tables."
        )
    saved = []
    for name, sql in bind.execute(
        sa.text("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'")
    ).all():
        if any(re.search(r"\b" + re.escape(t) + r"\b", sql) for t in tables):
            saved.append((name, sql))
            op.execute(f'DROP TRIGGER IF EXISTS "{name}"')
    try:
        yield
    finally:
        for _name, sql in saved:
            op.execute(sql)


def _drop_leftover_batch_table() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "_alembic_tmp_portfolio" in inspector.get_table_names():
        rows = bind.execute(sa.text("SELECT COUNT(*) FROM _alembic_tmp_portfolio")).scalar()
        if rows == 0:
            op.drop_table("_alembic_tmp_portfolio")


def upgrade() -> None:
    _drop_leftover_batch_table()

    with _sqlite_rebuild_guard(["portfolio", "chat_session", "ingestion_request"]):
        _upgrade_tables()


def _upgrade_tables() -> None:
    with op.batch_alter_table("portfolio") as batch:
        batch.add_column(sa.Column("owner_user_id", sa.String(36), nullable=True))
        batch.create_foreign_key(
            "fk_portfolio_owner_user_id", "users", ["owner_user_id"], ["id"], ondelete="CASCADE"
        )
        batch.create_index("ix_portfolio_owner_user_id", ["owner_user_id"])

    with op.batch_alter_table("chat_session") as batch:
        batch.add_column(sa.Column("owner_user_id", sa.String(36), nullable=True))
        batch.create_foreign_key(
            "fk_chat_session_owner_user_id", "users", ["owner_user_id"], ["id"], ondelete="CASCADE"
        )
        batch.create_index("ix_chat_session_owner_user_id", ["owner_user_id"])

    with op.batch_alter_table("ingestion_request") as batch:
        batch.add_column(sa.Column("requested_by_user_id", sa.String(36), nullable=True))
        batch.create_foreign_key(
            "fk_ingestion_request_requested_by_user_id",
            "users",
            ["requested_by_user_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index("ix_ingestion_request_requested_by_user_id", ["requested_by_user_id"])


def downgrade() -> None:
    with _sqlite_rebuild_guard(["portfolio", "chat_session", "ingestion_request"]):
        _downgrade_tables()


def _downgrade_tables() -> None:
    with op.batch_alter_table("ingestion_request") as batch:
        batch.drop_index("ix_ingestion_request_requested_by_user_id")
        batch.drop_constraint("fk_ingestion_request_requested_by_user_id", type_="foreignkey")
        batch.drop_column("requested_by_user_id")

    with op.batch_alter_table("chat_session") as batch:
        batch.drop_index("ix_chat_session_owner_user_id")
        batch.drop_constraint("fk_chat_session_owner_user_id", type_="foreignkey")
        batch.drop_column("owner_user_id")

    with op.batch_alter_table("portfolio") as batch:
        batch.drop_index("ix_portfolio_owner_user_id")
        batch.drop_constraint("fk_portfolio_owner_user_id", type_="foreignkey")
        batch.drop_column("owner_user_id")
