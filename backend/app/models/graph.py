"""Graph projection metadata and dead-letter queue models."""

from datetime import UTC, datetime

from sqlalchemy import (
    DateTime,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.db.base import Base

# Dialect-portable JSON type
JsonType = JSON().with_variant(JSONB, "postgresql")


class OutboxDeadLetter(Base):
    """Dead-letter queue for permanently failed outbox events."""

    __tablename__ = "outbox_dead_letter"

    dead_letter_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JsonType, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class GraphProjectionMetadata(Base):
    """Version and lag metadata tracking the Neo4j graph projection state."""

    __tablename__ = "graph_projection_metadata"

    key: Mapped[str] = mapped_column(String(50), primary_key=True, default="current")
    graph_projection_version: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="v1.0",
    )
    corpus_version: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="v1.0-pilot",
    )
    search_index_version: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="v1.0",
    )
    node_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    edge_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_rebuilt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )
