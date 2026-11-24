"""M4.9: Order Decision Snapshot and Journal Schema.

Revision ID: 0019_m4_9_decision_snapshots
Revises: 0018_m4_7_simulation_clock
Create Date: 2026-11-24 16:15:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0019_m4_9_decision_snapshots"
down_revision: str | None = "0018_m4_7_simulation_clock"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Create order_decision_snapshot table
    op.create_table(
        "order_decision_snapshot",
        sa.Column("snapshot_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("order_id", sa.String(length=36), nullable=False),
        sa.Column("portfolio_id", sa.String(length=36), nullable=False),
        sa.Column("reasons", sa.JSON(), nullable=False),
        sa.Column("planned_holding_period", sa.String(length=20), nullable=True),
        sa.Column("private_note", sa.Text(), nullable=True),
        sa.Column("price_at_order", sa.Numeric(14, 4), nullable=False),
        sa.Column("as_of_date", sa.String(length=50), nullable=False),
        sa.Column("preview_metrics", sa.JSON(), nullable=False),
        sa.Column("weight_before_pct", sa.Numeric(6, 2), nullable=False),
        sa.Column("weight_after_pct", sa.Numeric(6, 2), nullable=False),
        sa.Column("cash_before", sa.Numeric(18, 2), nullable=False),
        sa.Column("cash_after", sa.Numeric(18, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["order.order_id"],
            ondelete="CASCADE",
            name="fk_snapshot_order_id",
        ),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolio.portfolio_id"],
            ondelete="CASCADE",
            name="fk_snapshot_portfolio_id",
        ),
        sa.UniqueConstraint("order_id", name="uq_order_decision_snapshot_order_id"),
    )
    op.create_index("ix_order_decision_snapshot_portfolio_id", "order_decision_snapshot", ["portfolio_id"])

    # 2. Immutable trigger on SQLite
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute(
            """
            CREATE TRIGGER IF NOT EXISTS trg_no_update_order_decision_snapshot
            BEFORE UPDATE ON order_decision_snapshot
            BEGIN
                SELECT RAISE(ABORT, 'order_decision_snapshot is immutable: UPDATE operation is prohibited');
            END;
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS trg_no_update_order_decision_snapshot;")
    op.drop_index("ix_order_decision_snapshot_portfolio_id", table_name="order_decision_snapshot")
    op.drop_table("order_decision_snapshot")
