"""Candidate extraction models

Revision ID: 0005_candidate_extraction_models
Revises: 0004_chunk_hybrid_index
Create Date: 2026-10-26 14:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0005_candidate_extraction_models"
down_revision: str | None = "0004_chunk_hybrid_index"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    extraction_run_status = postgresql.ENUM(
        "PENDING",
        "RUNNING",
        "COMPLETED",
        "FAILED",
        name="extraction_run_status",
        create_type=False,
    )
    extraction_run_status.create(op.get_bind(), checkfirst=True)

    candidate_status = postgresql.ENUM(
        "CANDIDATE",
        "REJECTED",
        name="candidate_status",
        create_type=False,
    )
    candidate_status.create(op.get_bind(), checkfirst=True)

    # 1. extraction_run table
    op.create_table(
        "extraction_run",
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("model_id", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("schema_version", sa.String(length=32), server_default="v1", nullable=False),
        sa.Column("status", extraction_run_status, server_default="PENDING", nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("config_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("cost_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("chunks_processed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("candidates_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rejected_count", sa.Integer(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["version_id"], ["document_version.version_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index("ix_extraction_run_version_id", "extraction_run", ["version_id"])

    # 2. candidate_fact table
    op.create_table(
        "candidate_fact",
        sa.Column("candidate_id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("subject_mention", sa.String(length=256), nullable=False),
        sa.Column("subject_entity_id", sa.String(length=36), nullable=True),
        sa.Column("relation_type", sa.String(length=64), nullable=True),
        sa.Column("object_mention", sa.String(length=256), nullable=False),
        sa.Column("object_entity_id", sa.String(length=36), nullable=True),
        sa.Column("value_numeric", sa.Numeric(precision=20, scale=4), nullable=True),
        sa.Column("unit", sa.String(length=64), nullable=True),
        sa.Column("period", sa.String(length=64), nullable=True),
        sa.Column("basis", sa.String(length=64), nullable=True),
        sa.Column("evidence_chunk_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_page", sa.Integer(), nullable=False),
        sa.Column("evidence_quote", sa.Text(), nullable=False),
        sa.Column("evidence_bbox", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "confidence", sa.Numeric(precision=4, scale=3), server_default="0.850", nullable=False
        ),
        sa.Column("status", candidate_status, server_default="CANDIDATE", nullable=False),
        sa.Column("raw_llm_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["run_id"], ["extraction_run.run_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_chunk_id"], ["chunk.chunk_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("candidate_id"),
    )
    op.create_index("ix_candidate_fact_run_id", "candidate_fact", ["run_id"])
    op.create_index("ix_candidate_fact_evidence_chunk_id", "candidate_fact", ["evidence_chunk_id"])
    op.create_index("ix_candidate_fact_relation_type", "candidate_fact", ["relation_type"])
    op.create_index(
        "ix_candidate_fact_run_chunk", "candidate_fact", ["run_id", "evidence_chunk_id"]
    )
    op.create_index("ix_candidate_fact_status", "candidate_fact", ["status"])

    # 3. rejected_candidate table
    op.create_table(
        "rejected_candidate",
        sa.Column("rejection_id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_chunk_id", sa.String(length=36), nullable=True),
        sa.Column("reason", sa.String(length=128), nullable=False),
        sa.Column("raw_candidate_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["run_id"], ["extraction_run.run_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("rejection_id"),
    )
    op.create_index("ix_rejected_candidate_run_id", "rejected_candidate", ["run_id"])
    op.create_index(
        "ix_rejected_candidate_evidence_chunk_id", "rejected_candidate", ["evidence_chunk_id"]
    )

    # 4. llm_cache table
    op.create_table(
        "llm_cache",
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("chunk_hash", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("model_id", sa.String(length=64), nullable=False),
        sa.Column("response_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("token_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("cache_key"),
    )
    op.create_index("ix_llm_cache_chunk_hash", "llm_cache", ["chunk_hash"])


def downgrade() -> None:
    op.drop_index("ix_llm_cache_chunk_hash", table_name="llm_cache")
    op.drop_table("llm_cache")

    op.drop_index("ix_rejected_candidate_evidence_chunk_id", table_name="rejected_candidate")
    op.drop_index("ix_rejected_candidate_run_id", table_name="rejected_candidate")
    op.drop_table("rejected_candidate")

    op.drop_index("ix_candidate_fact_status", table_name="candidate_fact")
    op.drop_index("ix_candidate_fact_run_chunk", table_name="candidate_fact")
    op.drop_index("ix_candidate_fact_relation_type", table_name="candidate_fact")
    op.drop_index("ix_candidate_fact_evidence_chunk_id", table_name="candidate_fact")
    op.drop_index("ix_candidate_fact_run_id", table_name="candidate_fact")
    op.drop_table("candidate_fact")

    op.drop_index("ix_extraction_run_version_id", table_name="extraction_run")
    op.drop_table("extraction_run")

    op.execute("DROP TYPE IF EXISTS candidate_status;")
    op.execute("DROP TYPE IF EXISTS extraction_run_status;")
