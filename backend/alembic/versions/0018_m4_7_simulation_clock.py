"""M4.7: Add simulation clock and replay columns to portfolio table.

Revision ID: 0018_m4_7_simulation_clock
Revises: 0017_create_chat_and_unknown_terms_tables
Create Date: 2026-11-24 15:30:00.000000

"""

from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0018_m4_7_simulation_clock"
down_revision: str | None = "0017_create_chat_and_unknown_terms_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute("ALTER TABLE portfolio ADD COLUMN mode VARCHAR(20) NOT NULL DEFAULT 'LIVE_PRACTICE'")
        op.execute("ALTER TABLE portfolio ADD COLUMN scenario_id VARCHAR(100)")
        op.execute("ALTER TABLE portfolio ADD COLUMN sim_start DATE")
        op.execute("ALTER TABLE portfolio ADD COLUMN sim_end DATE")
        op.execute("ALTER TABLE portfolio ADD COLUMN sim_date DATE")
        op.execute("ALTER TABLE portfolio ADD COLUMN is_finished BOOLEAN NOT NULL DEFAULT 0")
    else:
        with op.batch_alter_table("portfolio") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "mode",
                    sa.String(length=20),
                    nullable=False,
                    server_default="LIVE_PRACTICE",
                )
            )
            batch_op.add_column(
                sa.Column("scenario_id", sa.String(length=100), nullable=True)
            )
            batch_op.add_column(sa.Column("sim_start", sa.Date(), nullable=True))
            batch_op.add_column(sa.Column("sim_end", sa.Date(), nullable=True))
            batch_op.add_column(sa.Column("sim_date", sa.Date(), nullable=True))
            batch_op.add_column(
                sa.Column(
                    "is_finished",
                    sa.Boolean(),
                    nullable=False,
                    server_default=sa.text("0"),
                )
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute("ALTER TABLE portfolio DROP COLUMN is_finished")
        op.execute("ALTER TABLE portfolio DROP COLUMN sim_date")
        op.execute("ALTER TABLE portfolio DROP COLUMN sim_end")
        op.execute("ALTER TABLE portfolio DROP COLUMN sim_start")
        op.execute("ALTER TABLE portfolio DROP COLUMN scenario_id")
        op.execute("ALTER TABLE portfolio DROP COLUMN mode")
    else:
        with op.batch_alter_table("portfolio") as batch_op:
            batch_op.drop_column("is_finished")
            batch_op.drop_column("sim_date")
            batch_op.drop_column("sim_end")
            batch_op.drop_column("sim_start")
            batch_op.drop_column("scenario_id")
            batch_op.drop_column("mode")
