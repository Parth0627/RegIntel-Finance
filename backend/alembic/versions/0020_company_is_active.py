"""Company active flag: hide registry companies without a valid filing, without deleting them.

Revision ID: 0020_company_is_active
Revises: 0019_m4_9_decision_snapshots
Create Date: 2026-11-26 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020_company_is_active"
down_revision: str | None = "0019_m4_9_decision_snapshots"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("company") as batch:
        batch.add_column(sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column("inactive_reason", sa.String(length=255), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("company") as batch:
        batch.drop_column("inactive_reason")
        batch.drop_column("is_active")
