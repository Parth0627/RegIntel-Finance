"""Coverage and onboarding models: sector_group on company and ingestion_request table

Revision ID: 0011_coverage_and_onboarding
Revises: 0010_neo4j_graph_projection
Create Date: 2026-11-02 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0011_coverage_and_onboarding"
down_revision: str | None = "0010_neo4j_graph_projection"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ingestion_status_enum = sa.Enum(
    "PENDING",
    "FULFILLED",
    "REJECTED",
    name="ingestion_request_status_enum",
)


def upgrade() -> None:
    # 1. Add sector_group column and index to company table
    op.add_column(
        "company",
        sa.Column("sector_group", sa.String(length=100), nullable=True),
    )
    op.create_index("ix_company_sector_group", "company", ["sector_group"])

    # 2. Create ingestion_request table
    op.create_table(
        "ingestion_request",
        sa.Column("request_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("canonical_name", sa.String(length=255), nullable=False),
        sa.Column("cin", sa.String(length=21), nullable=True),
        sa.Column("requested_by", sa.String(length=100), nullable=False, server_default="user"),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column(
            "status",
            ingestion_status_enum,
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["company.company_id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_ingestion_request_company_id", "ingestion_request", ["company_id"])
    op.create_index("ix_ingestion_request_status", "ingestion_request", ["status"])
    op.create_index("ix_ingestion_request_created_at", "ingestion_request", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_ingestion_request_created_at", table_name="ingestion_request")
    op.drop_index("ix_ingestion_request_status", table_name="ingestion_request")
    op.drop_index("ix_ingestion_request_company_id", table_name="ingestion_request")
    op.drop_table("ingestion_request")
    
    # Drop enum in postgresql
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        postgresql.ENUM(name="ingestion_request_status_enum").drop(bind, checkfirst=True)

    op.drop_index("ix_company_sector_group", table_name="company")
    op.drop_column("company", "sector_group")

