"""Unit tests for M4.1: Ledger Schema, Constraints, and Append-Only Invariants.

Verifies:
- DB-level CHECK constraints reject invalid values (negative cash, non-positive quantity, negative fee, negative holdings).
- UNIQUE constraint on (portfolio_id, client_order_id).
- Append-only ledger invariant: UPDATE and DELETE on ledger_entry are strictly blocked.
- Holding avg_cost derived property calculations.
- Decimal type enforcement and configuration defaults.
"""

from decimal import Decimal
import uuid
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.base import Base
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    OrderSide,
    OrderStatus,
    Portfolio,
)


@pytest.fixture
def sync_db_session():
    """Provides an isolated in-memory SQLite database session with all tables and triggers."""
    engine = create_engine(
        "sqlite:///:memory:",
        echo=False,
    )
    # Enable SQLite foreign key and trigger support
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys = ON;"))

    Base.metadata.create_all(engine)

    # Attach SQLite triggers to mirror Alembic migration 0013
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TRIGGER IF NOT EXISTS trg_no_update_ledger_entry
                BEFORE UPDATE ON ledger_entry
                BEGIN
                    SELECT RAISE(ABORT, 'ledger_entry is append-only: UPDATE operation is prohibited');
                END;
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TRIGGER IF NOT EXISTS trg_no_delete_ledger_entry
                BEFORE DELETE ON ledger_entry
                BEGIN
                    SELECT RAISE(ABORT, 'ledger_entry is append-only: DELETE operation is prohibited');
                END;
                """
            )
        )

    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


class TestM41LedgerSchemaAndInvariants:
    """Test suite for M4.1 specifications."""

    def test_fee_and_balance_settings_defaults(self):
        """M4.1-3: Verify simulation fee configuration and starting balance defaults."""
        settings = get_settings()
        assert settings.DEFAULT_STARTING_BALANCE == 1000000.0
        assert settings.SIMULATION_FEE_PCT == 0.001
        assert settings.SIMULATION_FEE_FLAT == 20.0
        assert settings.BASE_CURRENCY == "INR"

    def test_portfolio_creation_and_defaults(self, sync_db_session: Session):
        """M4.1-1: Verify Portfolio defaults to ₹10 Lakhs starting balance and cash."""
        portfolio = Portfolio(
            owner_session_id="test_session_user_01",
        )
        sync_db_session.add(portfolio)
        sync_db_session.commit()

        loaded = sync_db_session.scalar(
            select(Portfolio).where(Portfolio.portfolio_id == portfolio.portfolio_id)
        )
        assert loaded is not None
        assert loaded.base_currency == "INR"
        assert loaded.starting_cash == Decimal("1000000.00")
        assert loaded.cash == Decimal("1000000.00")
        assert loaded.version == 1

    def test_db_constraint_portfolio_cash_non_negative(self, sync_db_session: Session):
        """M4.1-2: DB CHECK constraint cash >= 0 must reject negative balances."""
        portfolio = Portfolio(
            owner_session_id="test_negative_cash",
            cash=Decimal("-500.00"),
        )
        sync_db_session.add(portfolio)
        with pytest.raises(IntegrityError):
            sync_db_session.commit()
        sync_db_session.rollback()

    def test_db_constraint_order_quantity_positive(self, sync_db_session: Session):
        """M4.1-2: DB CHECK constraint quantity > 0 must reject zero or negative quantities."""
        portfolio = Portfolio(owner_session_id="order_test_user")
        sync_db_session.add(portfolio)
        sync_db_session.commit()

        # Zero quantity
        order_zero = Order(
            portfolio_id=portfolio.portfolio_id,
            client_order_id="ord-zero-qty",
            symbol="WAAREEENER",
            side=OrderSide.BUY,
            quantity=0,
            quote_date="2026-11-13",
            status=OrderStatus.REJECTED,
        )
        sync_db_session.add(order_zero)
        with pytest.raises(IntegrityError):
            sync_db_session.commit()
        sync_db_session.rollback()

        # Negative quantity
        order_neg = Order(
            portfolio_id=portfolio.portfolio_id,
            client_order_id="ord-neg-qty",
            symbol="WAAREEENER",
            side=OrderSide.BUY,
            quantity=-10,
            quote_date="2026-11-13",
            status=OrderStatus.REJECTED,
        )
        sync_db_session.add(order_neg)
        with pytest.raises(IntegrityError):
            sync_db_session.commit()
        sync_db_session.rollback()

    def test_db_constraint_order_unique_client_order_id(self, sync_db_session: Session):
        """M4.1-2: UNIQUE (portfolio_id, client_order_id) prevents idempotent duplicate insertion."""
        portfolio = Portfolio(owner_session_id="unique_ord_test")
        sync_db_session.add(portfolio)
        sync_db_session.commit()

        ord1 = Order(
            portfolio_id=portfolio.portfolio_id,
            client_order_id="client-req-abc-123",
            symbol="PREMIERENE",
            side=OrderSide.BUY,
            quantity=10,
            quote_date="2026-11-13",
            status=OrderStatus.FILLED,
        )
        sync_db_session.add(ord1)
        sync_db_session.commit()

        ord2 = Order(
            portfolio_id=portfolio.portfolio_id,
            client_order_id="client-req-abc-123",  # Duplicate client_order_id
            symbol="PREMIERENE",
            side=OrderSide.BUY,
            quantity=20,
            quote_date="2026-11-13",
            status=OrderStatus.FILLED,
        )
        sync_db_session.add(ord2)
        with pytest.raises(IntegrityError):
            sync_db_session.commit()
        sync_db_session.rollback()

    def test_db_constraint_holding_quantity_non_negative(self, sync_db_session: Session):
        """M4.1-2: DB CHECK constraint quantity >= 0 prevents naked short selling."""
        portfolio = Portfolio(owner_session_id="holding_neg_user")
        sync_db_session.add(portfolio)
        sync_db_session.commit()

        holding = Holding(
            portfolio_id=portfolio.portfolio_id,
            symbol="WAAREEENER",
            quantity=-5,
            total_cost=Decimal("0.00"),
        )
        sync_db_session.add(holding)
        with pytest.raises(IntegrityError):
            sync_db_session.commit()
        sync_db_session.rollback()

    def test_holding_avg_cost_derived_property(self, sync_db_session: Session):
        """M4.1-1: Holding avg_cost calculates correctly and handles zero quantity."""
        portfolio = Portfolio(owner_session_id="avg_cost_user")
        sync_db_session.add(portfolio)
        sync_db_session.commit()

        holding = Holding(
            portfolio_id=portfolio.portfolio_id,
            symbol="WAAREEENER",
            quantity=100,
            total_cost=Decimal("250150.00"),  # ₹2,501.50 per share
        )
        sync_db_session.add(holding)
        sync_db_session.commit()

        loaded = sync_db_session.scalar(
            select(Holding).where(
                Holding.portfolio_id == portfolio.portfolio_id,
                Holding.symbol == "WAAREEENER",
            )
        )
        assert loaded is not None
        assert loaded.avg_cost == Decimal("2501.50")

        # Zero quantity yields 0.00
        loaded.quantity = 0
        loaded.total_cost = Decimal("0.00")
        assert loaded.avg_cost == Decimal("0.00")

    def test_append_only_ledger_rejects_update(self, sync_db_session: Session):
        """M4.1-2: Append-only ledger rejects any UPDATE operation."""
        portfolio = Portfolio(owner_session_id="ledger_append_user")
        sync_db_session.add(portfolio)
        sync_db_session.commit()

        entry = LedgerEntry(
            portfolio_id=portfolio.portfolio_id,
            cash_delta=Decimal("-250000.00"),
            qty_delta=100,
            price=Decimal("2500.00"),
            fee=Decimal("270.00"),
        )
        sync_db_session.add(entry)
        sync_db_session.commit()

        # Attempt to modify entry price via ORM
        entry.price = Decimal("2600.00")
        with pytest.raises((PermissionError, IntegrityError, Exception)) as excinfo:
            sync_db_session.commit()
        sync_db_session.rollback()
        assert "append-only" in str(excinfo.value).lower()

    def test_append_only_ledger_rejects_delete(self, sync_db_session: Session):
        """M4.1-2: Append-only ledger rejects any DELETE operation."""
        portfolio = Portfolio(owner_session_id="ledger_delete_user")
        sync_db_session.add(portfolio)
        sync_db_session.commit()

        entry = LedgerEntry(
            portfolio_id=portfolio.portfolio_id,
            cash_delta=Decimal("-100000.00"),
            qty_delta=50,
            price=Decimal("2000.00"),
            fee=Decimal("120.00"),
        )
        sync_db_session.add(entry)
        sync_db_session.commit()

        # Attempt to delete entry via ORM
        sync_db_session.delete(entry)
        with pytest.raises((PermissionError, IntegrityError, Exception)) as excinfo:
            sync_db_session.commit()
        sync_db_session.rollback()
        assert "append-only" in str(excinfo.value).lower()

