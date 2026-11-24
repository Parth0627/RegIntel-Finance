"""Chunk and hybrid index models

Revision ID: 0004_chunk_hybrid_index
Revises: 0003_parsing_models
Create Date: 2026-10-26 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004_chunk_hybrid_index"
down_revision: str | None = "0003_parsing_models"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    chunk_type_enum = postgresql.ENUM(
        "text",
        "table",
        "table_row_group",
        name="chunk_type_enum",
        create_type=False,
    )
    chunk_type_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "chunk",
        sa.Column("chunk_id", sa.String(length=36), nullable=False),
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("page_start", sa.Integer(), nullable=False),
        sa.Column("page_end", sa.Integer(), nullable=False),
        sa.Column("section_path", sa.Text(), server_default="", nullable=False),
        sa.Column("chunk_type", chunk_type_enum, server_default="text", nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column(
            "source_block_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("source_table_id", sa.String(length=36), nullable=True),
        sa.Column("embedding", Vector(384), nullable=True),
        sa.Column("tsv", postgresql.TSVECTOR(), nullable=True),
        sa.Column("index_version", sa.String(length=100), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["version_id"], ["document_version.version_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["company_id"], ["company.company_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_table_id"], ["table.table_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("chunk_id"),
    )

    op.create_index("ix_chunk_version_id", "chunk", ["version_id"])
    op.create_index("ix_chunk_company_id", "chunk", ["company_id"])
    op.create_index("idx_chunk_version_section", "chunk", ["version_id", "section_path"])
    op.create_index("idx_chunk_pages", "chunk", ["version_id", "page_start", "page_end"])

    # Full text search GIN index on PostgreSQL
    op.create_index(
        "ix_chunk_tsv",
        "chunk",
        ["tsv"],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index("ix_chunk_tsv", table_name="chunk", postgresql_using="gin")
    op.drop_index("idx_chunk_pages", table_name="chunk")
    op.drop_index("idx_chunk_version_section", table_name="chunk")
    op.drop_index("ix_chunk_company_id", table_name="chunk")
    op.drop_index("ix_chunk_version_id", table_name="chunk")
    op.drop_table("chunk")
    op.execute("DROP TYPE IF EXISTS chunk_type_enum;")
