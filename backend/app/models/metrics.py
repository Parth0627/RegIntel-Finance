import enum
from datetime import UTC, datetime

from sqlalchemy import (
    DateTime,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.db.base import Base

# Cross-dialect JSON type
JSONType = JSONB().with_variant(JSON(), "sqlite")


class MetricBasis(enum.StrEnum):
    CONSOLIDATED = "consolidated"
    STANDALONE = "standalone"


class MetricRegistry(Base):
    """Catalog of standardized financial and quantitative metrics used across M1-M4."""

    __tablename__ = "metric_registry"

    metric_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    allowed_bases: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    formula_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
