"""Entity resolution models

Revision ID: 0006_entity_resolution_models
Revises: 0005_candidate_extraction_models
Create Date: 2026-10-26 17:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0006_entity_resolution_models"
down_revision: str | None = "0005_candidate_extraction_models"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. entity table
    op.create_table(
        "entity",
        sa.Column("entity_id", sa.String(length=36), nullable=False),
        sa.Column("entity_type", sa.String(length=50), server_default="COMPANY", nullable=False),
        sa.Column("canonical_name", sa.String(length=255), nullable=False),
        sa.Column("cin", sa.String(length=21), nullable=True),
        sa.Column("isin", sa.String(length=12), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="APPROVED", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("entity_id"),
        sa.UniqueConstraint("cin", name="uq_entity_cin"),
    )
    op.create_index("ix_entity_canonical_name", "entity", ["canonical_name"])
    op.create_index("ix_entity_cin", "entity", ["cin"])
    op.create_index("ix_entity_isin", "entity", ["isin"])
    op.create_index("ix_entity_type", "entity", ["entity_type"])
    op.create_index("ix_entity_status", "entity", ["status"])

    # 2. entity_alias table
    op.create_table(
        "entity_alias",
        sa.Column("alias_id", sa.String(length=36), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=False),
        sa.Column("alias_text", sa.String(length=255), nullable=False),
        sa.Column("normalized_alias", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="APPROVED", nullable=False),
        sa.Column("source_evidence_id", sa.String(length=36), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["entity_id"], ["entity.entity_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("alias_id"),
    )
    op.create_index("ix_entity_alias_entity_id", "entity_alias", ["entity_id"])
    op.create_index("ix_entity_alias_normalized_alias", "entity_alias", ["normalized_alias"])
    op.create_index("ix_entity_alias_status", "entity_alias", ["status"])
    op.create_index("ix_entity_alias_norm_status", "entity_alias", ["normalized_alias", "status"])

    # 3. resolution_decision table
    json_type = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")

    op.create_table(
        "resolution_decision",
        sa.Column("decision_id", sa.String(length=36), nullable=False),
        sa.Column("mention_text", sa.Text(), nullable=False),
        sa.Column("candidate_entity_id", sa.String(length=36), nullable=True),
        sa.Column("method", sa.String(length=50), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=30), server_default="NEEDS_REVIEW", nullable=False),
        sa.Column(
            "decided_by",
            sa.String(length=100),
            server_default="system:entity_resolver",
            nullable=False,
        ),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("details", json_type, nullable=True),
        sa.ForeignKeyConstraint(["candidate_entity_id"], ["entity.entity_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("decision_id"),
    )
    op.create_index("ix_resolution_decision_mention", "resolution_decision", ["mention_text"])
    op.create_index(
        "ix_resolution_decision_candidate_id", "resolution_decision", ["candidate_entity_id"]
    )
    op.create_index("ix_resolution_decision_status", "resolution_decision", ["status"])

    # 4. entity_merge_audit table
    op.create_table(
        "entity_merge_audit",
        sa.Column("merge_id", sa.String(length=36), nullable=False),
        sa.Column("source_entity_id", sa.String(length=36), nullable=False),
        sa.Column("target_entity_id", sa.String(length=36), nullable=False),
        sa.Column("source_canonical_name", sa.String(length=255), nullable=False),
        sa.Column("moved_alias_ids", json_type, nullable=False),
        sa.Column("decided_by", sa.String(length=100), nullable=False),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["target_entity_id"], ["entity.entity_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("merge_id"),
    )
    op.create_index("ix_entity_merge_audit_source_id", "entity_merge_audit", ["source_entity_id"])
    op.create_index("ix_entity_merge_audit_target_id", "entity_merge_audit", ["target_entity_id"])


def downgrade() -> None:
    op.drop_table("entity_merge_audit")
    op.drop_table("resolution_decision")
    op.drop_table("entity_alias")
    op.drop_table("entity")
