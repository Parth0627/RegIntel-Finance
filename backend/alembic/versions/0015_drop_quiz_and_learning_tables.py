"""M3.6: Drop quiz, comprehension tasks, and learner study history tables.

Revision ID: 0015_drop_quiz_and_learning_tables
Revises: 0014_session_debrief_model
Create Date: 2026-11-17 18:35:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON

# revision identifiers, used by Alembic.
revision: str = "0015_drop_quiz_and_learning_tables"
down_revision: str | None = "0014_session_debrief_model"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

json_type = JSONB().with_variant(JSON(), "sqlite")


def upgrade() -> None:
    # Safely drop quiz and study tables if they exist
    conn = op.get_bind()
    insp = sa.inspect(conn)
    existing_tables = set(insp.get_table_names())

    if "learner_study_event" in existing_tables:
        op.drop_table("learner_study_event")
    if "learner_quiz_history" in existing_tables:
        op.drop_table("learner_quiz_history")
    if "learner_module_progress" in existing_tables:
        op.drop_table("learner_module_progress")
    if "quiz_question_record" in existing_tables:
        op.drop_table("quiz_question_record")
    if "learner_session" in existing_tables:
        op.drop_table("learner_session")


def downgrade() -> None:
    # Recreate the tables on downgrade
    op.create_table(
        "learner_session",
        sa.Column("session_id", sa.String(length=64), primary_key=True),
        sa.Column("learner_level", sa.String(length=32), nullable=False, server_default="intermediate"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "quiz_question_record",
        sa.Column("question_id", sa.String(length=64), primary_key=True),
        sa.Column("quiz_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("term_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("company_id", sa.String(length=64), nullable=True, index=True),
        sa.Column("question_type", sa.String(length=32), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("options", json_type, nullable=False),
        sa.Column("correct_option_id", sa.String(length=8), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("evidence_ids", json_type, nullable=False),
        sa.Column("hint", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "learner_module_progress",
        sa.Column("progress_id", sa.String(length=64), primary_key=True),
        sa.Column("session_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("company_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("module_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("terms_completed", json_type, nullable=False),
        sa.Column("score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_attempted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_completed", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "learner_quiz_history",
        sa.Column("attempt_id", sa.String(length=64), primary_key=True),
        sa.Column("session_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("quiz_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("question_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("term_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("selected_option_id", sa.String(length=8), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=False),
        sa.Column("time_spent_seconds", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "learner_study_event",
        sa.Column("event_id", sa.String(length=64), primary_key=True),
        sa.Column("session_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("event_type", sa.String(length=64), nullable=False, index=True),
        sa.Column("term_id", sa.String(length=64), nullable=True, index=True),
        sa.Column("company_id", sa.String(length=64), nullable=True, index=True),
        sa.Column("evidence_id", sa.String(length=64), nullable=True, index=True),
        sa.Column("task_time_seconds", sa.Float(), nullable=True),
        sa.Column("metadata_json", json_type, nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, index=True),
    )
