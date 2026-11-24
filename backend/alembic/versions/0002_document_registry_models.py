"""Document registry and versioning models

Revision ID: 0002_document_registry_models
Revises: 0001_initial_pgvector_sanity
Create Date: 2026-10-26 13:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_document_registry_models"
down_revision: str | None = "0001_initial_pgvector_sanity"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Company Table
    op.create_table(
        "company",
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("canonical_name", sa.String(length=255), nullable=False),
        sa.Column("cin", sa.String(length=21), nullable=True),
        sa.Column("isin", sa.String(length=12), nullable=True),
        sa.Column(
            "sector",
            sa.String(length=100),
            server_default="Renewable Energy",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("company_id"),
    )
    op.create_index("ix_company_canonical_name", "company", ["canonical_name"])
    op.create_index("ix_company_cin", "company", ["cin"], unique=True)
    op.create_index("ix_company_isin", "company", ["isin"])

    # 2. Document Table
    filing_type_enum = postgresql.ENUM(
        "DRHP",
        "RHP",
        "PROSPECTUS",
        "ANNUAL_REPORT",
        "ADDENDUM",
        "CORRIGENDUM",
        name="filing_type_enum",
        create_type=False,
    )
    filing_type_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "document",
        sa.Column("document_id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("filing_type", filing_type_enum, nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("source_url", sa.String(length=1024), nullable=False),
        sa.Column("filing_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["company_id"], ["company.company_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("document_id"),
    )
    op.create_index("ix_document_company_id", "document", ["company_id"])

    # 3. Document Version Table
    status_enum = postgresql.ENUM(
        "REGISTERED",
        "PARSING",
        "PARSED",
        "FAILED",
        name="document_version_status_enum",
        create_type=False,
    )
    status_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "document_version",
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("document_id", sa.String(length=36), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("version_label", sa.String(length=100), server_default="v1", nullable=False),
        sa.Column("supersedes_version_id", sa.String(length=36), nullable=True),
        sa.Column("storage_ref", sa.String(length=512), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("status", status_enum, server_default="REGISTERED", nullable=False),
        sa.Column(
            "ingested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["document_id"], ["document.document_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["supersedes_version_id"],
            ["document_version.version_id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("version_id"),
        sa.UniqueConstraint("document_id", "sha256", name="uq_document_sha256"),
    )
    op.create_index("ix_document_version_document_id", "document_version", ["document_id"])
    op.create_index("ix_document_version_sha256", "document_version", ["sha256"])
    op.create_index("idx_docversion_supersedes", "document_version", ["supersedes_version_id"])


def downgrade() -> None:
    op.drop_table("document_version")
    op.execute("DROP TYPE IF EXISTS document_version_status_enum;")
    op.drop_table("document")
    op.execute("DROP TYPE IF EXISTS filing_type_enum;")
    op.drop_table("company")
