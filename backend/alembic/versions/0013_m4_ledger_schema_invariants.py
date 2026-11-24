"""M4.1: Virtual Portfolio Ledger Schema, Constraints, and Append-Only Invariants

Revision ID: 0013_m4_ledger_schema_invariants
Revises: 0012_m2_instruments_universe
Create Date: 2026-11-13 23:45:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0013_m4_ledger_schema_invariants"
down_revision: str | None = "0012_m2_instruments_universe"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. portfolio table
    op.create_table(
        "portfolio",
        sa.Column("portfolio_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("owner_session_id", sa.String(length=100), nullable=False),
        sa.Column("base_currency", sa.String(length=10), nullable=False, server_default="INR"),
        sa.Column("starting_cash", sa.Numeric(18, 2), nullable=False, server_default="1000000.00"),
        sa.Column("cash", sa.Numeric(18, 2), nullable=False, server_default="1000000.00"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.CheckConstraint("cash >= 0", name="chk_portfolio_cash_non_negative"),
        sa.CheckConstraint("starting_cash >= 0", name="chk_portfolio_starting_cash_non_negative"),
    )
    op.create_index("ix_portfolio_owner_session_id", "portfolio", ["owner_session_id"])

    # 2. order table
    op.create_table(
        "order",
        sa.Column("order_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("portfolio_id", sa.String(length=36), nullable=False),
        sa.Column("client_order_id", sa.String(length=100), nullable=False),
        sa.Column("symbol", sa.String(length=50), nullable=False),
        sa.Column("side", sa.String(length=10), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("quote_id", sa.String(length=100), nullable=True),
        sa.Column("quote_date", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("reject_reason", sa.String(length=255), nullable=True),
        sa.Column("fee", sa.Numeric(18, 2), nullable=False, server_default="0.00"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolio.portfolio_id"],
            ondelete="CASCADE",
            name="fk_order_portfolio_id",
        ),
        sa.CheckConstraint("quantity > 0", name="chk_order_quantity_positive"),
        sa.CheckConstraint("fee >= 0", name="chk_order_fee_non_negative"),
        sa.UniqueConstraint("portfolio_id", "client_order_id", name="uq_order_portfolio_client_order_id"),
    )
    op.create_index("ix_order_portfolio_id", "order", ["portfolio_id"])
    op.create_index("ix_order_symbol", "order", ["symbol"])

    # 3. ledger_entry table
    op.create_table(
        "ledger_entry",
        sa.Column("entry_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("portfolio_id", sa.String(length=36), nullable=False),
        sa.Column("order_id", sa.String(length=36), nullable=True),
        sa.Column("cash_delta", sa.Numeric(18, 2), nullable=False),
        sa.Column("qty_delta", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(18, 2), nullable=False),
        sa.Column("fee", sa.Numeric(18, 2), nullable=False, server_default="0.00"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolio.portfolio_id"],
            ondelete="CASCADE",
            name="fk_ledger_entry_portfolio_id",
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["order.order_id"],
            ondelete="SET NULL",
            name="fk_ledger_entry_order_id",
        ),
        sa.CheckConstraint("price >= 0", name="chk_ledger_price_non_negative"),
        sa.CheckConstraint("fee >= 0", name="chk_ledger_fee_non_negative"),
    )
    op.create_index("ix_ledger_entry_portfolio_id", "ledger_entry", ["portfolio_id"])
    op.create_index("ix_ledger_entry_order_id", "ledger_entry", ["order_id"])

    # 4. holding table
    op.create_table(
        "holding",
        sa.Column("portfolio_id", sa.String(length=36), nullable=False),
        sa.Column("symbol", sa.String(length=50), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_cost", sa.Numeric(18, 2), nullable=False, server_default="0.00"),
        sa.PrimaryKeyConstraint("portfolio_id", "symbol", name="pk_holding"),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolio.portfolio_id"],
            ondelete="CASCADE",
            name="fk_holding_portfolio_id",
        ),
        sa.CheckConstraint("quantity >= 0", name="chk_holding_quantity_non_negative"),
        sa.CheckConstraint("total_cost >= 0", name="chk_holding_total_cost_non_negative"),
    )

    # 5. DB-Level Append-Only Triggers on ledger_entry
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute(
            """
            CREATE TRIGGER trg_no_update_ledger_entry
            BEFORE UPDATE ON ledger_entry
            BEGIN
                SELECT RAISE(ABORT, 'ledger_entry is append-only: UPDATE operation is prohibited');
            END;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_no_delete_ledger_entry
            BEFORE DELETE ON ledger_entry
            WHEN EXISTS (SELECT 1 FROM portfolio WHERE portfolio_id = OLD.portfolio_id)
            BEGIN
                SELECT RAISE(ABORT, 'ledger_entry is append-only: DELETE operation is prohibited');
            END;
            """
        )
    elif bind.dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION reject_ledger_entry_mutation()
            RETURNS TRIGGER AS $$
            BEGIN
                RAISE EXCEPTION 'ledger_entry is append-only: mutations are prohibited';
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_no_update_ledger_entry
            BEFORE UPDATE ON ledger_entry
            FOR EACH ROW EXECUTE FUNCTION reject_ledger_entry_mutation();
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_no_delete_ledger_entry
            BEFORE DELETE ON ledger_entry
            FOR EACH ROW EXECUTE FUNCTION reject_ledger_entry_mutation();
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS trg_no_update_ledger_entry;")
        op.execute("DROP TRIGGER IF EXISTS trg_no_delete_ledger_entry;")
    elif bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_no_update_ledger_entry ON ledger_entry;")
        op.execute("DROP TRIGGER IF EXISTS trg_no_delete_ledger_entry ON ledger_entry;")
        op.execute("DROP FUNCTION IF EXISTS reject_ledger_entry_mutation();")

    op.drop_table("holding")
    op.drop_index("ix_ledger_entry_order_id", table_name="ledger_entry")
    op.drop_index("ix_ledger_entry_portfolio_id", table_name="ledger_entry")
    op.drop_table("ledger_entry")
    op.drop_index("ix_order_symbol", table_name="order")
    op.drop_index("ix_order_portfolio_id", table_name="order")
    op.drop_table("order")
    op.drop_index("ix_portfolio_owner_session_id", table_name="portfolio")
    op.drop_table("portfolio")

