"""Virtual Portfolio Simulation Models (Module 4.1).

Defines double-entry accounting ledgers, orders, portfolios, and holdings.
Strictly adheres to Part A4 (Deterministic Math, Decimal types) and Part B (Check Constraints).
LedgerEntry is strictly append-only; mutations (UPDATE/DELETE) are blocked at DB and ORM layers.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    event,
)
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PortfolioMode(str, Enum):
    """Operating mode of the virtual portfolio."""
    LIVE_PRACTICE = "LIVE_PRACTICE"
    REPLAY = "REPLAY"


class OrderSide(str, Enum):
    """Direction of the virtual order."""
    BUY = "BUY"
    SELL = "SELL"


class OrderStatus(str, Enum):
    """Lifecycle state of the simulated order."""
    FILLED = "FILLED"
    REJECTED = "REJECTED"


class Portfolio(Base):
    """Root virtual portfolio container tracking cash and ownership."""
    __tablename__ = "portfolio"

    portfolio_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    owner_session_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    # Signed-in owner (auth). Legacy guest portfolios keep NULL and are not visible to anyone.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    base_currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    starting_cash: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("1000000.00")
    )
    cash: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("1000000.00")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # M4.7 Simulation Clock & Replay Mode
    mode: Mapped[PortfolioMode] = mapped_column(
        String(20), nullable=False, default=PortfolioMode.LIVE_PRACTICE
    )
    scenario_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sim_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    sim_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    sim_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_finished: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Relationships
    orders: Mapped[list["Order"]] = relationship(
        "Order", back_populates="portfolio", cascade="all, delete", passive_deletes=True
    )
    ledger_entries: Mapped[list["LedgerEntry"]] = relationship(
        "LedgerEntry", back_populates="portfolio", cascade="all, delete", passive_deletes=True
    )
    holdings: Mapped[list["Holding"]] = relationship(
        "Holding", back_populates="portfolio", cascade="all, delete", passive_deletes=True
    )
    debriefs: Mapped[list["SessionDebrief"]] = relationship(
        "SessionDebrief", back_populates="portfolio", cascade="all, delete", passive_deletes=True
    )
    decision_snapshots: Mapped[list["OrderDecisionSnapshot"]] = relationship(
        "OrderDecisionSnapshot", back_populates="portfolio", cascade="all, delete", passive_deletes=True
    )

    __table_args__ = (
        CheckConstraint("cash >= 0", name="chk_portfolio_cash_non_negative"),
        CheckConstraint("starting_cash >= 0", name="chk_portfolio_starting_cash_non_negative"),
    )


class Order(Base):
    """Simulated trade order submitted to the virtual ledger."""
    __tablename__ = "order"

    order_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    portfolio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("portfolio.portfolio_id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Signed-in owner, copied from the parent on insert (AUTH-5). NULL only for legacy rows.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    client_order_id: Mapped[str] = mapped_column(String(100), nullable=False)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    side: Mapped[OrderSide] = mapped_column(String(10), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    quote_id: Mapped[str | None] = mapped_column(String(100), nullable=True)  # price_snapshot_ref
    quote_date: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[OrderStatus] = mapped_column(String(20), nullable=False)
    reject_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    fee: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0.00"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="orders")
    ledger_entry: Mapped["LedgerEntry | None"] = relationship("LedgerEntry", back_populates="order", uselist=False)
    decision_snapshot: Mapped["OrderDecisionSnapshot | None"] = relationship(
        "OrderDecisionSnapshot", back_populates="order", uselist=False, cascade="all, delete", passive_deletes=True
    )

    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_order_quantity_positive"),
        CheckConstraint("fee >= 0", name="chk_order_fee_non_negative"),
        UniqueConstraint("portfolio_id", "client_order_id", name="uq_order_portfolio_client_order_id"),
    )


class LedgerEntry(Base):
    """Immutable, append-only double-entry transaction record.

    Modifications and deletions are strictly rejected at the database and application layers.
    """
    __tablename__ = "ledger_entry"

    entry_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    portfolio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("portfolio.portfolio_id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Signed-in owner, copied from the parent on insert (AUTH-5). NULL only for legacy rows.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    order_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("order.order_id", ondelete="SET NULL"), nullable=True, index=True
    )
    cash_delta: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    qty_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    fee: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0.00"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="ledger_entries")
    order: Mapped["Order | None"] = relationship("Order", back_populates="ledger_entry")

    __table_args__ = (
        CheckConstraint("price >= 0", name="chk_ledger_price_non_negative"),
        CheckConstraint("fee >= 0", name="chk_ledger_fee_non_negative"),
    )


class Holding(Base):
    """Aggregated portfolio position in a single equity symbol."""
    __tablename__ = "holding"

    portfolio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("portfolio.portfolio_id", ondelete="CASCADE"), primary_key=True
    )
    symbol: Mapped[str] = mapped_column(String(50), primary_key=True)
    # Signed-in owner, copied from the parent on insert (AUTH-5). NULL only for legacy rows.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_cost: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0.00")
    )

    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="holdings")

    @hybrid_property
    def avg_cost(self) -> Decimal:
        """Derived average acquisition cost per share."""
        if self.quantity > 0:
            return (self.total_cost / Decimal(str(self.quantity))).quantize(Decimal("0.01"))
        return Decimal("0.00")

    __table_args__ = (
        CheckConstraint("quantity >= 0", name="chk_holding_quantity_non_negative"),
        CheckConstraint("total_cost >= 0", name="chk_holding_total_cost_non_negative"),
    )


class SessionDebrief(Base):
    """Verified AI session debrief record (Module 4.4b).

    Persists generated bullet summaries, learning points, and metadata.
    Does not store any personally identifiable information (PII).
    """
    __tablename__ = "session_debrief"

    debrief_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    portfolio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("portfolio.portfolio_id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    # Signed-in owner, copied from the parent on insert (AUTH-5). NULL only for legacy rows.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    pack_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    tier: Mapped[str] = mapped_column(String(20), nullable=False, default="BEGINNER")
    content_json: Mapped[str] = mapped_column(Text, nullable=False)
    source_path: Mapped[str] = mapped_column(String(50), nullable=False)
    model_id: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(50), nullable=False, default="session_debrief_v1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="debriefs")


class OrderDecisionSnapshot(Base):
    """Immutable, point-in-time snapshot of user decision intent and visible context at order submission."""
    __tablename__ = "order_decision_snapshot"

    snapshot_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    order_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("order.order_id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    portfolio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("portfolio.portfolio_id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Signed-in owner, copied from the parent on insert (AUTH-5). NULL only for legacy rows.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    planned_holding_period: Mapped[str | None] = mapped_column(String(20), nullable=True)
    private_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_at_order: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    as_of_date: Mapped[str] = mapped_column(String(50), nullable=False)
    preview_metrics: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    weight_before_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("0.00"))
    weight_after_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("0.00"))
    cash_before: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    cash_after: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    order: Mapped["Order"] = relationship("Order", back_populates="decision_snapshot")
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="decision_snapshots")


# ---------------------------------------------------------------------------
# Append-Only Invariant: Block UPDATE and DELETE on LedgerEntry & OrderDecisionSnapshot
# ---------------------------------------------------------------------------

@event.listens_for(OrderDecisionSnapshot, "before_update")
def receive_snapshot_before_update(mapper, connection, target):
    raise PermissionError("order_decision_snapshot is immutable: UPDATE operation is strictly prohibited")


@event.listens_for(LedgerEntry, "before_update")
def receive_before_update(mapper, connection, target):
    raise PermissionError("ledger_entry is append-only: UPDATE operation is strictly prohibited")


@event.listens_for(LedgerEntry, "before_delete")
def receive_before_delete(mapper, connection, target):
    from sqlalchemy.orm import object_session
    sess = object_session(target)
    if sess and sess.info.get("allow_portfolio_deletion"):
        return
    if getattr(target, "_allow_cascade_delete", False):
        return
    raise PermissionError("ledger_entry is append-only: DELETE operation is strictly prohibited")



# ---------------------------------------------------------------------------
# Ownership: every child row carries its portfolio's owner (AUTH-5)
# ---------------------------------------------------------------------------

def _copy_portfolio_owner(mapper, connection, target):
    if getattr(target, "owner_user_id", None) is None and getattr(target, "portfolio_id", None):
        target.owner_user_id = connection.execute(
            Portfolio.__table__.select()
            .with_only_columns(Portfolio.__table__.c.owner_user_id)
            .where(Portfolio.__table__.c.portfolio_id == target.portfolio_id)
        ).scalar()


for _child in (Order, LedgerEntry, Holding, SessionDebrief, OrderDecisionSnapshot):
    event.listen(_child, "before_insert", _copy_portfolio_owner)
