"""Review queue models: ReviewItem, ReviewDecision

Revision ID: 0008_review_queue_models
Revises: 0007_validation_engine_models
Create Date: 2026-10-26 22:15:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0008_review_queue_models"
down_revision: str | None = "0007_validation_engine_models"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    json_type = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")

    # 1. review_item table
    op.create_table(
        "review_item",
        sa.Column("review_id", sa.String(length=36), nullable=False),
        sa.Column(
            "item_type",
            sa.Enum("FACT", "ENTITY_MATCH", "CONFLICT", name="review_item_type_enum"),
            nullable=False,
        ),
        sa.Column("fact_id", sa.String(length=36), nullable=True),
        sa.Column("decision_id", sa.String(length=36), nullable=True),
        sa.Column("company_id", sa.String(length=36), nullable=True),
        sa.Column("version_id", sa.String(length=36), nullable=True),
        sa.Column("reason_codes", json_type, nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="2"),
        sa.Column(
            "status",
            sa.Enum("OPEN", "IN_REVIEW", "RESOLVED", name="review_status_enum"),
            nullable=False,
            server_default="OPEN",
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("assigned_to", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["fact_id"], ["fact.fact_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["decision_id"], ["resolution_decision.decision_id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["company_id"], ["company.company_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["version_id"], ["document_version.version_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("review_id"),
    )
    op.create_index("ix_review_item_item_type", "review_item", ["item_type"])
    op.create_index("ix_review_item_status", "review_item", ["status"])
    op.create_index("ix_review_item_priority", "review_item", ["priority"])
    op.create_index("ix_review_item_fact_id", "review_item", ["fact_id"])
    op.create_index("ix_review_item_decision_id", "review_item", ["decision_id"])
    op.create_index("ix_review_item_company_id", "review_item", ["company_id"])
    op.create_index("ix_review_item_version_id", "review_item", ["version_id"])
    op.create_index("ix_review_item_assigned_to", "review_item", ["assigned_to"])
    op.create_index("ix_review_item_created_at", "review_item", ["created_at"])

    # 2. review_decision table
    op.create_table(
        "review_decision",
        sa.Column("decision_id", sa.String(length=36), nullable=False),
        sa.Column("review_id", sa.String(length=36), nullable=False),
        sa.Column(
            "action",
            sa.Enum(
                "ACCEPT",
                "REJECT",
                "EDIT_AND_ACCEPT",
                "MERGE_ENTITY",
                "APPROVE_ALIAS",
                "REJECT_ALIAS",
                "PICK_CONFLICT_WINNER",
                "KEEP_BOTH",
                name="review_action_enum",
            ),
            nullable=False,
        ),
        sa.Column("editor", sa.String(length=255), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("before_json", json_type, nullable=False),
        sa.Column("after_json", json_type, nullable=False),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["review_id"], ["review_item.review_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("decision_id"),
    )
    op.create_index("ix_review_decision_review_id", "review_decision", ["review_id"])
    op.create_index("ix_review_decision_action", "review_decision", ["action"])
    op.create_index("ix_review_decision_editor", "review_decision", ["editor"])
    op.create_index("ix_review_decision_decided_at", "review_decision", ["decided_at"])


def downgrade() -> None:
    op.drop_index("ix_review_decision_decided_at", table_name="review_decision")
    op.drop_index("ix_review_decision_editor", table_name="review_decision")
    op.drop_index("ix_review_decision_action", table_name="review_decision")
    op.drop_index("ix_review_decision_review_id", table_name="review_decision")
    op.drop_table("review_decision")

    op.drop_index("ix_review_item_created_at", table_name="review_item")
    op.drop_index("ix_review_item_assigned_to", table_name="review_item")
    op.drop_index("ix_review_item_version_id", table_name="review_item")
    op.drop_index("ix_review_item_company_id", table_name="review_item")
    op.drop_index("ix_review_item_decision_id", table_name="review_item")
    op.drop_index("ix_review_item_fact_id", table_name="review_item")
    op.drop_index("ix_review_item_priority", table_name="review_item")
    op.drop_index("ix_review_item_status", table_name="review_item")
    op.drop_index("ix_review_item_item_type", table_name="review_item")
    op.drop_table("review_item")

    # Drop postgres enums if postgresql
    bind = op.get_bind()
    if bind and bind.dialect.name == "postgresql":
        sa.Enum(name="review_action_enum").drop(bind, checkfirst=True)
        sa.Enum(name="review_status_enum").drop(bind, checkfirst=True)
        sa.Enum(name="review_item_type_enum").drop(bind, checkfirst=True)
