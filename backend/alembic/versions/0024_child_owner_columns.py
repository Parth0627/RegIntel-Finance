"""Owner column on every per-user child table (AUTH-5).

Adds owner_user_id (FK users.id, ON DELETE CASCADE, indexed) to order, ledger_entry, holding,
order_decision_snapshot, session_debrief and chat_message, and copies it from the parent
portfolio or chat session. Rows whose parent has no owner keep NULL: they are legacy data,
never shown to users, and reachable only through app/scripts/legacy_data.py.

The append-only tables (ledger_entry, order_decision_snapshot) stay append-only for every
existing column. The only allowed update is setting owner_user_id once, from NULL. On
PostgreSQL a ledger row may also be deleted after its portfolio is gone (account deletion),
matching the existing SQLite rule.

Run scripts/backup_user_data.py first.

Revision ID: 0024_child_owner_columns
Revises: 0023_otp_challenges
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from contextlib import contextmanager

import sqlalchemy as sa
from alembic import op

revision: str = "0024_child_owner_columns"
down_revision: str | None = "0023_otp_challenges"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# child table -> (parent table, parent key, child key)
CHILDREN: dict[str, tuple[str, str, str]] = {
    "order": ("portfolio", "portfolio_id", "portfolio_id"),
    "ledger_entry": ("portfolio", "portfolio_id", "portfolio_id"),
    "holding": ("portfolio", "portfolio_id", "portfolio_id"),
    "order_decision_snapshot": ("portfolio", "portfolio_id", "portfolio_id"),
    "session_debrief": ("portfolio", "portfolio_id", "portfolio_id"),
    "chat_message": ("chat_session", "id", "session_id"),
}

APPEND_ONLY = {
    "ledger_entry": ("trg_no_update_ledger_entry", "ledger_entry is append-only: UPDATE operation is prohibited"),
    "order_decision_snapshot": (
        "trg_no_update_order_decision_snapshot",
        "order_decision_snapshot is immutable: UPDATE operation is prohibited",
    ),
}


@contextmanager
def _sqlite_rebuild_guard(tables: Sequence[str]):
    """Same safety steps as 0022: foreign keys must be off during the SQLite table rebuild, and
    triggers that mention a rebuilt table are dropped for the rebuild and recreated after."""
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        yield
        return
    if bind.execute(sa.text("PRAGMA foreign_keys")).scalar():
        raise RuntimeError("Foreign keys are ON for the migration connection; refusing to rebuild tables.")
    saved = []
    for name, sql in bind.execute(sa.text("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'")).all():
        if any(re.search(r"\b" + re.escape(t) + r"\b", sql) for t in tables):
            saved.append((name, sql))
            op.execute(f'DROP TRIGGER IF EXISTS "{name}"')
    try:
        yield
    finally:
        for _name, sql in saved:
            op.execute(sql)


def _columns(table: str) -> list[str]:
    return [c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)]


def _replace_append_only_triggers() -> None:
    """Block updates of every column except owner_user_id; allow setting the owner once."""
    bind = op.get_bind()
    for table, (trigger, message) in APPEND_ONLY.items():
        locked = ", ".join(f'"{c}"' for c in _columns(table) if c != "owner_user_id")
        owner_trigger = f"trg_owner_once_{table}"
        if bind.dialect.name == "sqlite":
            op.execute(f'DROP TRIGGER IF EXISTS "{trigger}"')
            op.execute(
                f"""
                CREATE TRIGGER {trigger}
                BEFORE UPDATE OF {locked} ON "{table}"
                BEGIN
                    SELECT RAISE(ABORT, '{message}');
                END;
                """
            )
            op.execute(
                f"""
                CREATE TRIGGER {owner_trigger}
                BEFORE UPDATE OF owner_user_id ON "{table}"
                WHEN OLD.owner_user_id IS NOT NULL
                BEGIN
                    SELECT RAISE(ABORT, '{table} owner can only be set once');
                END;
                """
            )
        elif bind.dialect.name == "postgresql":
            function = "reject_ledger_entry_mutation" if table == "ledger_entry" else f"reject_{table}_update"
            op.execute(
                f"""
                CREATE OR REPLACE FUNCTION {function}()
                RETURNS TRIGGER AS $$
                BEGIN
                    RAISE EXCEPTION '{message}';
                END;
                $$ LANGUAGE plpgsql;
                """
            )
            op.execute(f'DROP TRIGGER IF EXISTS {trigger} ON "{table}"')
            op.execute(
                f"""
                CREATE TRIGGER {trigger}
                BEFORE UPDATE OF {locked} ON "{table}"
                FOR EACH ROW EXECUTE FUNCTION {function}();
                """
            )
            op.execute(
                f"""
                CREATE TRIGGER {owner_trigger}
                BEFORE UPDATE OF owner_user_id ON "{table}"
                FOR EACH ROW WHEN (OLD.owner_user_id IS NOT NULL)
                EXECUTE FUNCTION {function}();
                """
            )

    if bind.dialect.name == "postgresql":
        # Ledger rows may go once their portfolio has gone (account deletion cascades), as on SQLite
        op.execute(
            """
            CREATE OR REPLACE FUNCTION reject_ledger_entry_delete()
            RETURNS TRIGGER AS $$
            BEGIN
                IF EXISTS (SELECT 1 FROM portfolio WHERE portfolio_id = OLD.portfolio_id) THEN
                    RAISE EXCEPTION 'ledger_entry is append-only: DELETE operation is prohibited';
                END IF;
                RETURN OLD;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        op.execute("DROP TRIGGER IF EXISTS trg_no_delete_ledger_entry ON ledger_entry")
        op.execute(
            """
            CREATE TRIGGER trg_no_delete_ledger_entry
            BEFORE DELETE ON ledger_entry
            FOR EACH ROW EXECUTE FUNCTION reject_ledger_entry_delete();
            """
        )


def upgrade() -> None:
    tables = list(CHILDREN)
    with _sqlite_rebuild_guard(tables):
        for table in tables:
            with op.batch_alter_table(table) as batch:
                batch.add_column(sa.Column("owner_user_id", sa.String(36), nullable=True))
                batch.create_foreign_key(
                    f"fk_{table}_owner_user_id", "users", ["owner_user_id"], ["id"], ondelete="CASCADE"
                )
                batch.create_index(f"ix_{table}_owner_user_id", ["owner_user_id"])
        # Copy the owner from the parent while the append-only triggers are out of the way
        for table, (parent, parent_key, child_key) in CHILDREN.items():
            op.execute(
                f'UPDATE "{table}" SET owner_user_id = '
                f'(SELECT p.owner_user_id FROM "{parent}" p WHERE p."{parent_key}" = "{table}"."{child_key}") '
                f"WHERE owner_user_id IS NULL"
            )
    _replace_append_only_triggers()


def downgrade() -> None:
    bind = op.get_bind()
    for table in APPEND_ONLY:
        if bind.dialect.name == "sqlite":
            op.execute(f'DROP TRIGGER IF EXISTS "trg_owner_once_{table}"')
        elif bind.dialect.name == "postgresql":
            op.execute(f'DROP TRIGGER IF EXISTS trg_owner_once_{table} ON "{table}"')
    tables = list(CHILDREN)
    with _sqlite_rebuild_guard(tables):
        for table in reversed(tables):
            with op.batch_alter_table(table) as batch:
                batch.drop_index(f"ix_{table}_owner_user_id")
                batch.drop_constraint(f"fk_{table}_owner_user_id", type_="foreignkey")
                batch.drop_column("owner_user_id")
    # Restore the original whole-row update triggers
    for table, (trigger, message) in APPEND_ONLY.items():
        if bind.dialect.name == "sqlite":
            op.execute(f'DROP TRIGGER IF EXISTS "{trigger}"')
            op.execute(
                f"""
                CREATE TRIGGER {trigger}
                BEFORE UPDATE ON "{table}"
                BEGIN
                    SELECT RAISE(ABORT, '{message}');
                END;
                """
            )
        elif bind.dialect.name == "postgresql":
            function = "reject_ledger_entry_mutation" if table == "ledger_entry" else f"reject_{table}_update"
            op.execute(f'DROP TRIGGER IF EXISTS {trigger} ON "{table}"')
            op.execute(
                f'CREATE TRIGGER {trigger} BEFORE UPDATE ON "{table}" FOR EACH ROW EXECUTE FUNCTION {function}();'
            )
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_no_delete_ledger_entry ON ledger_entry")
        op.execute(
            "CREATE TRIGGER trg_no_delete_ledger_entry BEFORE DELETE ON ledger_entry "
            "FOR EACH ROW EXECUTE FUNCTION reject_ledger_entry_mutation();"
        )
        op.execute("DROP FUNCTION IF EXISTS reject_ledger_entry_delete();")
