"""Neo4j graph projection metadata and dead-letter queue models

Revision ID: 0010_neo4j_graph_projection
Revises: 0009_metric_registry
Create Date: 2026-10-28 17:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0010_neo4j_graph_projection"
down_revision: str | None = "0009_metric_registry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Add retry columns to outbox_event
    op.add_column(
        "outbox_event",
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "outbox_event",
        sa.Column("last_error", sa.Text(), nullable=True),
    )
    op.add_column(
        "outbox_event",
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
    )

    # 2. Create outbox_dead_letter table
    json_type = sa.JSON().with_variant(postgresql.JSONB, "postgresql")
    op.create_table(
        "outbox_dead_letter",
        sa.Column("dead_letter_id", sa.String(length=36), nullable=False),
        sa.Column("event_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("payload", json_type, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("dead_letter_id"),
    )
    op.create_index(
        "ix_outbox_dead_letter_event_id",
        "outbox_dead_letter",
        ["event_id"],
        unique=False,
    )
    op.create_index(
        "ix_outbox_dead_letter_event_type",
        "outbox_dead_letter",
        ["event_type"],
        unique=False,
    )

    # 3. Create graph_projection_metadata table
    op.create_table(
        "graph_projection_metadata",
        sa.Column("key", sa.String(length=50), nullable=False),
        sa.Column(
            "graph_projection_version",
            sa.String(length=50),
            nullable=False,
            server_default="v1.0",
        ),
        sa.Column(
            "corpus_version",
            sa.String(length=50),
            nullable=False,
            server_default="v1.0-pilot",
        ),
        sa.Column(
            "search_index_version",
            sa.String(length=50),
            nullable=False,
            server_default="v1.0",
        ),
        sa.Column("node_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("edge_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_rebuilt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("graph_projection_metadata")
    op.drop_index("ix_outbox_dead_letter_event_type", table_name="outbox_dead_letter")
    op.drop_index("ix_outbox_dead_letter_event_id", table_name="outbox_dead_letter")
    op.drop_table("outbox_dead_letter")
    op.drop_column("outbox_event", "processed_at")
    op.drop_column("outbox_event", "last_error")
    op.drop_column("outbox_event", "retry_count")
