"""M2.0 and M2.1: Instrument universe, index memberships, entity linking, and market data snapshots

Revision ID: 0012_m2_instruments_universe
Revises: 0011_coverage_and_onboarding
Create Date: 2026-11-04 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0012_m2_instruments_universe"
down_revision: str | None = "0011_coverage_and_onboarding"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. instrument table
    op.create_table(
        "instrument",
        sa.Column("instrument_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("symbol", sa.String(length=50), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False, server_default="NSE"),
        sa.Column("isin", sa.String(length=12), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("sector", sa.String(length=100), nullable=True),
        sa.Column("industry", sa.String(length=100), nullable=True),
        sa.Column("size_bucket", sa.String(length=20), nullable=False, server_default="UNKNOWN"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_instrument_symbol", "instrument", ["symbol"])
    op.create_index("ix_instrument_isin", "instrument", ["isin"])
    op.create_index("ix_instrument_name", "instrument", ["name"])
    op.create_index("ix_instrument_sector", "instrument", ["sector"])
    op.create_index("ix_instrument_size_bucket", "instrument", ["size_bucket"])
    op.create_index("ix_instrument_exchange_symbol", "instrument", ["exchange", "symbol"], unique=True)

    # 2. instrument_alias table
    op.create_table(
        "instrument_alias",
        sa.Column("alias_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("instrument_id", sa.String(length=36), sa.ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False),
        sa.Column("alias_text", sa.String(length=255), nullable=False),
        sa.Column("normalized_alias", sa.String(length=255), nullable=False),
    )
    op.create_index("ix_instrument_alias_inst_id", "instrument_alias", ["instrument_id"])
    op.create_index("ix_instrument_alias_norm", "instrument_alias", ["normalized_alias"])

    # 3. index_membership table
    op.create_table(
        "index_membership",
        sa.Column("membership_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("instrument_id", sa.String(length=36), sa.ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False),
        sa.Column("index_name", sa.String(length=100), nullable=False),
        sa.Column("as_of_list_date", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_index_membership_inst_id", "index_membership", ["instrument_id"])
    op.create_index("ix_index_membership_idx_name", "index_membership", ["index_name"])
    op.create_index("ix_index_membership_inst_idx", "index_membership", ["instrument_id", "index_name"], unique=True)

    # 4. instrument_entity_link table
    op.create_table(
        "instrument_entity_link",
        sa.Column("link_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("instrument_id", sa.String(length=36), sa.ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("entity_id", sa.String(length=36), sa.ForeignKey("entity.entity_id", ondelete="CASCADE"), nullable=False),
        sa.Column("matched_by", sa.String(length=20), nullable=False, server_default="ISIN"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_inst_entity_link_entity_id", "instrument_entity_link", ["entity_id"])

    # 5. price_bar table
    op.create_table(
        "price_bar",
        sa.Column("bar_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("instrument_id", sa.String(length=36), sa.ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("open", sa.Numeric(14, 4), nullable=False),
        sa.Column("high", sa.Numeric(14, 4), nullable=False),
        sa.Column("low", sa.Numeric(14, 4), nullable=False),
        sa.Column("close", sa.Numeric(14, 4), nullable=False),
        sa.Column("volume", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("adjusted", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_price_bar_inst_id", "price_bar", ["instrument_id"])
    op.create_index("ix_price_bar_trade_date", "price_bar", ["trade_date"])
    op.create_index("ix_price_bar_unique_record", "price_bar", ["instrument_id", "trade_date", "adjusted"], unique=True)

    # 6. quote_snapshot table
    op.create_table(
        "quote_snapshot",
        sa.Column("quote_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("instrument_id", sa.String(length=36), sa.ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("ltp", sa.Numeric(14, 4), nullable=False),
        sa.Column("change", sa.Numeric(14, 4), nullable=False, server_default="0.0"),
        sa.Column("change_pct", sa.Numeric(8, 4), nullable=False, server_default="0.0"),
        sa.Column("as_of", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
    )

    # 7. fundamental_snapshot table
    op.create_table(
        "fundamental_snapshot",
        sa.Column("snapshot_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("instrument_id", sa.String(length=36), sa.ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False),
        sa.Column("metric_key", sa.String(length=50), nullable=False),
        sa.Column("value", sa.Numeric(20, 6), nullable=True),
        sa.Column("unit", sa.String(length=30), nullable=True),
        sa.Column("period", sa.String(length=30), nullable=True),
        sa.Column("basis", sa.String(length=20), nullable=True),
        sa.Column("as_of", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("raw_json", sa.Text(), nullable=True),
    )
    op.create_index("ix_fund_snapshot_inst_id", "fundamental_snapshot", ["instrument_id"])
    op.create_index("ix_fund_snapshot_inst_metric", "fundamental_snapshot", ["instrument_id", "metric_key"], unique=True)

    # 8. shareholding_snapshot table
    op.create_table(
        "shareholding_snapshot",
        sa.Column("snapshot_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("instrument_id", sa.String(length=36), sa.ForeignKey("instrument.instrument_id", ondelete="CASCADE"), nullable=False),
        sa.Column("quarter_end", sa.String(length=20), nullable=False),
        sa.Column("promoter_pct", sa.Numeric(6, 3), nullable=False),
        sa.Column("fii_pct", sa.Numeric(6, 3), nullable=False),
        sa.Column("dii_pct", sa.Numeric(6, 3), nullable=False),
        sa.Column("public_pct", sa.Numeric(6, 3), nullable=False),
        sa.Column("pledged_pct", sa.Numeric(6, 3), nullable=False, server_default="0.0"),
        sa.Column("num_shareholders", sa.BigInteger(), nullable=True),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("as_of", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_shareholding_inst_id", "shareholding_snapshot", ["instrument_id"])
    op.create_index("ix_shareholding_inst_quarter", "shareholding_snapshot", ["instrument_id", "quarter_end"], unique=True)

    # 9. provider_run table
    op.create_table(
        "provider_run",
        sa.Column("run_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("started", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ok", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("rows", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("error", sa.Text(), nullable=True),
    )
    op.create_index("ix_provider_run_provider", "provider_run", ["provider"])


def downgrade() -> None:
    op.drop_table("provider_run")
    op.drop_table("shareholding_snapshot")
    op.drop_table("fundamental_snapshot")
    op.drop_table("quote_snapshot")
    op.drop_table("price_bar")
    op.drop_table("instrument_entity_link")
    op.drop_table("index_membership")
    op.drop_table("instrument_alias")
    op.drop_table("instrument")

