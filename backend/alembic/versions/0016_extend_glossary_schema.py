"""M3.7: Extend glossary schema with pedagogical fields and review audit log.

Revision ID: 0016_extend_glossary_schema
Revises: 0015_drop_quiz_and_learning_tables
Create Date: 2026-11-17 22:35:00.000000

"""

from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON

# revision identifiers, used by Alembic.
revision: str = "0016_extend_glossary_schema"
down_revision: str | None = "0015_drop_quiz_and_learning_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

json_type = JSONB().with_variant(JSON(), "sqlite")


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = {c["name"] for c in insp.get_columns("glossary_term")}

    if "plain_meaning" not in cols:
        op.add_column("glossary_term", sa.Column("plain_meaning", sa.Text(), nullable=True))
    if "why_it_matters" not in cols:
        op.add_column("glossary_term", sa.Column("why_it_matters", sa.Text(), nullable=True))
    if "how_to_read" not in cols:
        op.add_column("glossary_term", sa.Column("how_to_read", sa.Text(), nullable=True))
    if "simple_analogy" not in cols:
        op.add_column("glossary_term", sa.Column("simple_analogy", sa.Text(), nullable=True))
    if "common_misconceptions" not in cols:
        op.add_column("glossary_term", sa.Column("common_misconceptions", json_type, nullable=False, server_default="[]"))
    if "limitations" not in cols:
        op.add_column("glossary_term", sa.Column("limitations", sa.Text(), nullable=True))
    if "related_term_ids" not in cols:
        op.add_column("glossary_term", sa.Column("related_term_ids", json_type, nullable=False, server_default="[]"))
    if "history_note" not in cols:
        op.add_column("glossary_term", sa.Column("history_note", sa.Text(), nullable=True))
    if "example_metric_id" not in cols:
        op.add_column("glossary_term", sa.Column("example_metric_id", sa.String(length=64), nullable=True))
    if "audit_log" not in cols:
        op.add_column("glossary_term", sa.Column("audit_log", json_type, nullable=False, server_default="[]"))


def downgrade() -> None:
    # Use batch_alter_table for SQLite compatibility
    with op.batch_alter_table("glossary_term") as batch_op:
        batch_op.drop_column("audit_log")
        batch_op.drop_column("example_metric_id")
        batch_op.drop_column("history_note")
        batch_op.drop_column("related_term_ids")
        batch_op.drop_column("limitations")
        batch_op.drop_column("common_misconceptions")
        batch_op.drop_column("simple_analogy")
        batch_op.drop_column("how_to_read")
        batch_op.drop_column("why_it_matters")
        batch_op.drop_column("plain_meaning")
