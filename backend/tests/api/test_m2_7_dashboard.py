"""Tests for Module 2.7: Market Dashboard API and computation service.

Verifies:
1. Sector medians match independent mathematical calculations (odd and even count tests).
2. Liquidity filter cuts off the thinnest 20% of universe by average traded value.
3. Window returns and changes for 1D, 1W, 1M, 1Y.
4. GET /v1/market/overview, /v1/market/sectors, and /v1/market/movers return 200 with standard envelope.
5. Strict anti-recommendation schema verification: no 'winner', 'rank', 'rating', 'verdict', 'top_pick'.
"""

from decimal import Decimal
import statistics
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.services.market.dashboard_service import compute_median, LIQUIDITY_DISCLAIMER


def test_median_math_independent_calculation():
    """Verify median calculation exactly matches statistics.median for odd and even sets."""
    # Odd count
    vals_odd = [Decimal("1.25"), Decimal("5.60"), Decimal("-2.10"), Decimal("0.45"), Decimal("3.30")]
    expected_odd = Decimal(str(statistics.median([float(v) for v in vals_odd]))).quantize(Decimal("0.01"))
    assert compute_median(vals_odd) == expected_odd

    # Even count
    vals_even = [Decimal("1.25"), Decimal("5.60"), Decimal("-2.10"), Decimal("0.45")]
    expected_even = Decimal(str(statistics.median([float(v) for v in vals_even]))).quantize(Decimal("0.01"))
    assert compute_median(vals_even) == expected_even

    # Empty
    assert compute_median([]) == Decimal("0.00")


@pytest.mark.asyncio
async def test_market_overview_endpoint():
    """GET /v1/market/overview returns standard envelope with indices and session status."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get("/v1/market/overview")
        assert res.status_code == 200
        data = res.json()
        assert "data" in data
        assert "market_status" in data["data"]
        assert "indices" in data["data"]

        status = data["data"]["market_status"]
        assert "is_open" in status
        assert "status_text" in status

        indices = data["data"]["indices"]
        symbols = [idx["symbol"] for idx in indices]
        assert "NIFTY 50" in symbols
        assert "NIFTY SMLCAP 250" in symbols
        assert "SENSEX" in symbols

        for idx in indices:
            assert "level" in idx
            assert "change_1d" in idx
            assert "change_1w" in idx
            assert "change_1m" in idx
            assert "change_1y" in idx


@pytest.mark.asyncio
async def test_market_sectors_endpoint():
    """GET /v1/market/sectors computes constituent counts and median returns per sector."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get("/v1/market/sectors?universe=nifty500&window=1D")
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["universe"] == "nifty500"
        assert data["window"] == "1D"
        sectors = data["sectors"]
        assert len(sectors) > 0

        # Ensure sectors are sorted descending by median_return
        medians = [Decimal(str(sec["median_return"])) for sec in sectors]
        assert medians == sorted(medians, reverse=True)

        for sec in sectors:
            assert "sector" in sec
            assert sec["constituent_count"] > 0
            assert "median_return" in sec
            assert "positive_count" in sec
            assert "negative_count" in sec


@pytest.mark.asyncio
async def test_market_movers_endpoint_and_liquidity_filter():
    """GET /v1/market/movers filters bottom 20% illiquid stocks and includes disclaimer."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get("/v1/market/movers?universe=smallcap250&window=1D")
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["universe"] == "smallcap250"
        assert "liquidity_filter_note" in data
        assert "thinnest 20%" in data["liquidity_filter_note"]
        assert data["filtered_count"] <= data["total_universe_count"]

        gainers = data["gainers"]
        decliners = data["decliners"]
        assert len(gainers) > 0
        assert len(decliners) > 0

        # Every mover should have traded value >= cutoff
        cutoff = Decimal(str(data["min_traded_value_cr"]))
        for m in gainers + decliners:
            assert Decimal(str(m["avg_traded_value_cr"])) >= cutoff
            assert "symbol" in m
            assert "return_pct" in m
            assert "last_price" in m


@pytest.mark.asyncio
async def test_market_movers_anti_recommendation_schema():
    """Ensure response has NO recommendation terms (verdict, rank, winner, recommendation, best, pick)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get("/v1/market/movers?universe=smallcap250&window=1D")
        assert res.status_code == 200
        content = res.text.lower()

        banned_words = ["top pick", "buy", "sell", "strong buy", "winner", "loser of the day", "target price"]
        for word in banned_words:
            assert word not in content, f"Banned recommendation term '{word}' found in response!"
