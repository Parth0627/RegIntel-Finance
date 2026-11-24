"""Validation engine models: Fact, Evidence, FactEvidence, ValidationResult, OutboxEvent

Revision ID: 0007_validation_engine_models
Revises: 0006_entity_resolution_models
Create Date: 2026-10-26 20:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0007_validation_engine_models"
down_revision: str | None = "0006_entity_resolution_models"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    json_type = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")

    # 1. evidence table
    op.create_table(
        "evidence",
        sa.Column("evidence_id", sa.String(length=36), nullable=False),
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("bbox", json_type, nullable=True),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("section_path", sa.Text(), nullable=True),
        sa.Column("table_id", sa.String(length=36), nullable=True),
        sa.Column("cell_ref", sa.String(length=50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["version_id"], ["document_version.version_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("evidence_id"),
    )
    op.create_index("ix_evidence_version_id", "evidence", ["version_id"])
    op.create_index("ix_evidence_page", "evidence", ["page"])

    # 2. fact table
    op.create_table(
        "fact",
        sa.Column("fact_id", sa.String(length=36), nullable=False),
        sa.Column("subject_entity_id", sa.String(length=36), nullable=True),
        sa.Column("relation_type", sa.String(length=50), nullable=False),
        sa.Column("object_entity_id", sa.String(length=36), nullable=True),
        sa.Column("value_numeric", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("unit", sa.String(length=50), nullable=True),
        sa.Column("period", sa.String(length=100), nullable=True),
        sa.Column("basis", sa.String(length=50), nullable=True),
        sa.Column("status", sa.String(length=30), server_default="CANDIDATE", nullable=False),
        sa.Column("extraction_run_id", sa.String(length=36), nullable=True),
        sa.Column("candidate_id", sa.String(length=36), nullable=True),
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("fact_key", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["subject_entity_id"], ["entity.entity_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["object_entity_id"], ["entity.entity_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["extraction_run_id"], ["extraction_run.run_id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"], ["candidate_fact.candidate_id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["version_id"], ["document_version.version_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("fact_id"),
    )
    op.create_index("ix_fact_relation_type", "fact", ["relation_type"])
    op.create_index("ix_fact_status", "fact", ["status"])
    op.create_index("ix_fact_version_id", "fact", ["version_id"])
    op.create_index("ix_fact_fact_key", "fact", ["fact_key"])
    op.create_index(
        "ix_fact_lookup",
        "fact",
        ["subject_entity_id", "relation_type", "object_entity_id"],
    )
    op.create_index("ix_fact_key_version", "fact", ["fact_key", "version_id"])

    # 3. fact_evidence junction table
    op.create_table(
        "fact_evidence",
        sa.Column("fact_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["fact_id"], ["fact.fact_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.evidence_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("fact_id", "evidence_id"),
    )
    op.create_index("ix_fact_evidence_fact_id", "fact_evidence", ["fact_id"])
    op.create_index("ix_fact_evidence_evidence_id", "fact_evidence", ["evidence_id"])

    # 4. validation_result table
    op.create_table(
        "validation_result",
        sa.Column("result_id", sa.String(length=36), nullable=False),
        sa.Column("fact_id", sa.String(length=36), nullable=False),
        sa.Column("check_name", sa.String(length=50), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("detail_json", json_type, nullable=True),
        sa.Column(
            "run_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["fact_id"], ["fact.fact_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("result_id"),
    )
    op.create_index("ix_validation_result_fact_id", "validation_result", ["fact_id"])
    op.create_index("ix_validation_result_check_name", "validation_result", ["check_name"])

    # 5. outbox_event table
    op.create_table(
        "outbox_event",
        sa.Column("event_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("payload", json_type, nullable=False),
        sa.Column("status", sa.String(length=20), server_default="PENDING", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("event_id"),
    )
    op.create_index("ix_outbox_event_type", "outbox_event", ["event_type"])
    op.create_index("ix_outbox_event_status", "outbox_event", ["status"])


def downgrade() -> None:
    op.drop_table("outbox_event")
    op.drop_table("validation_result")
    op.drop_table("fact_evidence")
    op.drop_table("fact")
    op.drop_table("evidence")
