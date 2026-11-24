"""Parsing models: page, block, table, table_cell

Revision ID: 0003_parsing_models
Revises: 0002_document_registry_models
Create Date: 2026-10-26 13:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003_parsing_models"
down_revision: str | None = "0002_document_registry_models"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Page Table
    op.create_table(
        "page",
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("width", sa.Float(), nullable=False),
        sa.Column("height", sa.Float(), nullable=False),
        sa.Column("ocr_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("ocr_confidence", sa.Float(), nullable=True),
        sa.Column("text_quality_flag", sa.String(length=32), nullable=True),
        sa.ForeignKeyConstraint(
            ["version_id"], ["document_version.version_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("page_id"),
        sa.UniqueConstraint("version_id", "page_number", name="uq_page_version_number"),
    )
    op.create_index("ix_page_version_id", "page", ["version_id"])
    op.create_index("idx_page_version_number", "page", ["version_id", "page_number"])

    # 2. Block Table
    block_type_enum = postgresql.ENUM(
        "heading",
        "paragraph",
        "list_item",
        "table_caption",
        "footnote",
        "other",
        name="block_type_enum",
        create_type=False,
    )
    block_type_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "block",
        sa.Column("block_id", sa.String(length=36), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("block_type", block_type_enum, nullable=False),
        sa.Column("reading_order", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("bbox", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("section_path", sa.Text(), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["page_id"], ["page.page_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("block_id"),
    )
    op.create_index("ix_block_page_id", "block", ["page_id"])
    op.create_index("idx_block_page_reading", "block", ["page_id", "reading_order"])

    # 3. Table Table
    op.create_table(
        "table",
        sa.Column("table_id", sa.String(length=36), nullable=False),
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("caption", sa.Text(), nullable=True),
        sa.Column("bbox", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("header_rows", sa.Integer(), server_default="1", nullable=False),
        sa.Column("section_path", sa.Text(), server_default="", nullable=False),
        sa.Column("part_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("parent_table_id", sa.String(length=36), nullable=True),
        sa.ForeignKeyConstraint(
            ["version_id"], ["document_version.version_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["page_id"], ["page.page_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_table_id"], ["table.table_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("table_id"),
    )
    op.create_index("idx_table_version", "table", ["version_id"])
    op.create_index("idx_table_page", "table", ["page_id"])

    # 4. TableCell Table
    op.create_table(
        "table_cell",
        sa.Column("cell_id", sa.String(length=36), nullable=False),
        sa.Column("table_id", sa.String(length=36), nullable=False),
        sa.Column("row_idx", sa.Integer(), nullable=False),
        sa.Column("col_idx", sa.Integer(), nullable=False),
        sa.Column("rowspan", sa.Integer(), server_default="1", nullable=False),
        sa.Column("colspan", sa.Integer(), server_default="1", nullable=False),
        sa.Column("text", sa.Text(), server_default="", nullable=False),
        sa.Column("is_header", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("bbox", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["table_id"], ["table.table_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("cell_id"),
    )
    op.create_index("ix_table_cell_table_id", "table_cell", ["table_id"])
    op.create_index("idx_cell_table_coords", "table_cell", ["table_id", "row_idx", "col_idx"])


def downgrade() -> None:
    op.drop_table("table_cell")
    op.drop_table("table")
    op.drop_table("block")
    op.execute("DROP TYPE IF EXISTS block_type_enum;")
    op.drop_table("page")
