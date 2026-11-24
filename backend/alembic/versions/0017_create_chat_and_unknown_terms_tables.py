"""M3.8: Create chat_session, chat_message, and unknown_term tables.

Revision ID: 0017_create_chat_and_unknown_terms_tables
Revises: 0016_extend_glossary_schema
Create Date: 2026-11-19 23:15:00.000000

"""

from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON

# revision identifiers, used by Alembic.
revision: str = "0017_create_chat_and_unknown_terms_tables"
down_revision: str | None = "0016_extend_glossary_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

json_type = JSONB().with_variant(JSON(), "sqlite")


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    existing_tables = set(insp.get_table_names())

    if "chat_session" not in existing_tables:
        op.create_table(
            "chat_session",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("user_id", sa.String(length=128), nullable=False, index=True),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "chat_message" not in existing_tables:
        op.create_table(
            "chat_message",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column(
                "session_id",
                sa.String(length=36),
                sa.ForeignKey("chat_session.id", ondelete="CASCADE"),
                nullable=False,
                index=True,
            ),
            sa.Column("role", sa.String(length=32), nullable=False),
            sa.Column("content_json", json_type, nullable=False),
            sa.Column("mode", sa.String(length=32), nullable=False, server_default="GROUNDED"),
            sa.Column("model_id", sa.String(length=128), nullable=True),
            sa.Column("source_path", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "unknown_term" not in existing_tables:
        op.create_table(
            "unknown_term",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("term_text", sa.String(length=255), nullable=False, unique=True, index=True),
            sa.Column("count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING", index=True),
            sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    existing_tables = set(insp.get_table_names())

    if "unknown_term" in existing_tables:
        op.drop_table("unknown_term")
    if "chat_message" in existing_tables:
        op.drop_table("chat_message")
    if "chat_session" in existing_tables:
        op.drop_table("chat_session")
