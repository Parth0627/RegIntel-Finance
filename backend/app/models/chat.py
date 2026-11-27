"""RegIntel Finance - Module 3.8 Chatbot & Unknown Terms Storage Models.

Defines persistence schema for:
- chat_session: Conversation threads
- chat_message: Individual grounded and general responses with structured content_json
- unknown_term: Unanswered term triage queue for administrator review
"""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    DateTime,
    event,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base

# Cross-dialect JSON type
JSONType = JSONB().with_variant(JSON(), "sqlite")


class ChatSession(Base):
    """User conversation thread with financial terms chatbot."""

    __tablename__ = "chat_session"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(String(128), nullable=False, default="anonymous_learner", index=True)
    # Signed-in owner (auth). Legacy sessions keep NULL and are not visible to anyone.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="New Conversation")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    messages: Mapped[list["ChatMessage"]] = relationship(
        "ChatMessage",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at",
    )


class ChatMessage(Base):
    """Single message entry in a chat session."""

    __tablename__ = "chat_message"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("chat_session.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Signed-in owner, copied from the parent on insert (AUTH-5). NULL only for legacy rows.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    role: Mapped[str] = mapped_column(String(32), nullable=False)  # 'user', 'assistant', 'system'
    content_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="GROUNDED")  # GROUNDED, GENERAL, REDIRECT, CLARIFICATION
    model_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source_path: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 'groq', 'gemini', 'template'
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    session: Mapped["ChatSession"] = relationship("ChatSession", back_populates="messages")


class UnknownTerm(Base):
    """Triage record for search and conversational terms missing from glossary."""

    __tablename__ = "unknown_term"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    term_text: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING", index=True)  # PENDING, DRAFTED, IGNORED
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


def _copy_session_owner(mapper, connection, target):
    """Every chat message carries its session's owner (AUTH-5)."""
    if target.owner_user_id is None and target.session_id:
        table = ChatSession.__table__
        target.owner_user_id = connection.execute(
            table.select().with_only_columns(table.c.owner_user_id).where(table.c.id == target.session_id)
        ).scalar()


event.listen(ChatMessage, "before_insert", _copy_session_owner)
