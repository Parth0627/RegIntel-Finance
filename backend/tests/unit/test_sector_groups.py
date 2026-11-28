"""Shared sector groups: one mapping for Market Overview, Company Intelligence and Compare."""

from app.services.sector_groups import (
    BANKING,
    NBFC,
    OTHER,
    POWER,
    SECTOR_GROUPS,
    group_for_instrument,
    group_for_registry,
)


def test_twelve_groups_in_display_order():
    assert len(SECTOR_GROUPS) == 12
    assert SECTOR_GROUPS[0] == BANKING
    assert len(set(SECTOR_GROUPS)) == 12


def test_banks_are_split_from_other_financials():
    assert group_for_instrument("HDFCBANK", "Financial Services", "HDFC Bank Ltd.") == BANKING
    assert group_for_instrument("SBIN", "Financial Services", "State Bank of India") == BANKING
    assert group_for_instrument("EQUITASBNK", "Financial Services", "Equitas Small Finance Bank Ltd.") == BANKING
    assert group_for_instrument("BAJFINANCE", "Financial Services", "Bajaj Finance Ltd.") == NBFC
    assert group_for_instrument("HDBFS", "Financial Services", "HDB Financial Services Limited") == NBFC


def test_solar_makers_are_power_and_renewables_not_capital_goods():
    for sym in ("WAAREEENER", "PREMIERENE", "SAATVIKGL", "EMMVEE", "SUZLON"):
        assert group_for_instrument(sym, "Capital Goods", "x") == POWER


def test_linked_registry_group_wins_over_nse_industry():
    assert group_for_instrument("XYZ", "Capital Goods", "X Ltd", registry_group="Solar and renewables") == POWER


def test_old_registry_names_map_to_shared_groups():
    assert group_for_registry("Solar and renewables") == POWER
    assert group_for_registry("Housing and NBFC") == NBFC
    assert group_for_registry("Pharma") == "Pharma and healthcare"
    assert group_for_registry("Consumer and internet") == "Consumer and retail"
    assert group_for_registry("Autos and EV") == "Autos and EV"
    # Already a shared group name: kept as is
    assert group_for_registry("Telecom") == "Telecom"


def test_groww_is_a_financial_company():
    assert (
        group_for_registry("Consumer and internet", name="Billionbrains Garage Ventures Private Limited") == NBFC
    )
    assert group_for_instrument("GROWW", "Financial Services", "Billionbrains") == NBFC


def test_unknown_values_fall_back_to_other():
    assert group_for_instrument("NIFTY 50", None, "NIFTY 50 Index") == OTHER
    assert group_for_registry(None, None, "Mystery Corp") == OTHER
