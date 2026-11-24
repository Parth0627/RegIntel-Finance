"""M4.4b: AI Session Debrief Schema

Revision ID: 0014_session_debrief_model
Revises: 0013_m4_ledger_schema_invariants
Create Date: 2026-11-15 10:15:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0014_session_debrief_model"
down_revision: str | None = "0013_m4_ledger_schema_invariants"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "session_debrief",
        sa.Column("debrief_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "portfolio_id",
            sa.String(length=36),
            sa.ForeignKey("portfolio.portfolio_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("user_id", sa.String(length=100), nullable=False),
        sa.Column("pack_hash", sa.String(length=64), nullable=False),
        sa.Column("tier", sa.String(length=20), nullable=False, server_default="BEGINNER"),
        sa.Column("content_json", sa.Text(), nullable=False),
        sa.Column("source_path", sa.String(length=50), nullable=False),
        sa.Column("model_id", sa.String(length=100), nullable=False),
        sa.Column("prompt_version", sa.String(length=50), nullable=False, server_default="session_debrief_v1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_session_debrief_portfolio_id", "session_debrief", ["portfolio_id"])
    op.create_index("ix_session_debrief_user_id", "session_debrief", ["user_id"])
    op.create_index("ix_session_debrief_pack_hash", "session_debrief", ["pack_hash"])


def downgrade() -> None:
    op.drop_index("ix_session_debrief_pack_hash", table_name="session_debrief")
    op.drop_index("ix_session_debrief_user_id", table_name="session_debrief")
    op.drop_index("ix_session_debrief_portfolio_id", table_name="session_debrief")
    op.drop_table("session_debrief")

