"""Metric registry catalog and seeds

Revision ID: 0009_metric_registry
Revises: 0008_review_queue_models
Create Date: 2026-10-28 15:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0009_metric_registry"
down_revision: str | None = "0008_review_queue_models"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_METRICS = [
    {
        "metric_id": "revenue_from_operations",
        "name": "Revenue from Operations",
        "unit": "INR Crore",
        "allowed_bases": ["consolidated", "standalone"],
        "formula_id": None,
        "description": (
            "Total revenue generated from operating activities as disclosed in financial"
            " statements."
        ),
    },
    {
        "metric_id": "pat_net_profit",
        "name": "Profit After Tax / Net Profit",
        "unit": "INR Crore",
        "allowed_bases": ["consolidated", "standalone"],
        "formula_id": None,
        "description": "Restated profit or loss for the year/period after all tax expenses.",
    },
    {
        "metric_id": "ebitda",
        "name": "EBITDA",
        "unit": "INR Crore",
        "allowed_bases": ["consolidated", "standalone"],
        "formula_id": "formula_ebitda_v1",
        "description": "Earnings before interest, taxes, depreciation, and amortization.",
    },
    {
        "metric_id": "total_assets",
        "name": "Total Assets",
        "unit": "INR Crore",
        "allowed_bases": ["consolidated", "standalone"],
        "formula_id": None,
        "description": "Total non-current and current assets recorded on balance sheet date.",
    },
    {
        "metric_id": "net_worth",
        "name": "Net Worth / Total Equity",
        "unit": "INR Crore",
        "allowed_bases": ["consolidated", "standalone"],
        "formula_id": None,
        "description": "Total equity attributable to owners of the company.",
    },
    {
        "metric_id": "total_debt",
        "name": "Total Debt / Borrowings",
        "unit": "INR Crore",
        "allowed_bases": ["consolidated", "standalone"],
        "formula_id": None,
        "description": "Sum of non-current borrowings and current borrowings.",
    },
]


def upgrade() -> None:
    json_type = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")

    # 1. Create metric_registry table
    metric_table = op.create_table(
        "metric_registry",
        sa.Column("metric_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("allowed_bases", json_type, nullable=False),
        sa.Column("formula_id", sa.String(length=64), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("metric_id"),
        sa.UniqueConstraint("name"),
    )

    # 2. Seed default metrics
    op.bulk_insert(metric_table, DEFAULT_METRICS)


def downgrade() -> None:
    op.drop_table("metric_registry")
