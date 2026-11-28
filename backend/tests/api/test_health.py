from datetime import date, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from app.services.m1_graph.graph_store import InMemoryGraphStore


def _engine(ok: bool = True) -> MagicMock:
    engine = MagicMock()
    engine.dialect.name = "sqlite"
    conn = AsyncMock()
    conn.execute = AsyncMock() if ok else AsyncMock(side_effect=Exception("DB connection failed"))
    engine.connect.return_value.__aenter__.return_value = conn
    return engine


def _store(nodes: int) -> InMemoryGraphStore:
    store = InMemoryGraphStore()
    store._nodes = {f"n{i}": {} for i in range(nodes)}
    store._edges = {f"e{i}": {} for i in range(max(0, nodes - 1))}
    return store


def _patches(engine: MagicMock, store: InMemoryGraphStore, latest: date | None):
    return (
        patch("app.api.v1.health.async_engine", engine),
        patch("app.api.v1.health.get_graph_store", return_value=store),
        patch("app.api.v1.health._latest_price_date", return_value=latest),
    )


@pytest.mark.asyncio
async def test_health_all_components_up(async_client: AsyncClient) -> None:
    """Database answers, graph is loaded and prices are recent: overall ok."""
    p1, p2, p3 = _patches(_engine(), _store(5), date.today() - timedelta(days=1))
    with p1, p2, p3:
        response = await async_client.get("/v1/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    services = data["data"]["services"]
    assert services["database"] == "up"
    assert services["graph"] == "up"
    assert services["prices"] == "up"
    assert services["llm"] in ("on", "off")
    assert data["data"]["details"]["graph"]["nodes"] == 5
    assert data["data"]["details"]["database"]["engine"] == "sqlite"
    # Services this project does not use are not reported
    assert "redis" not in services and "neo4j" not in services


@pytest.mark.asyncio
async def test_health_database_down_is_partial(async_client: AsyncClient) -> None:
    p1, p2, p3 = _patches(_engine(ok=False), _store(3), date.today())
    with p1, p2, p3:
        response = await async_client.get("/v1/health")

    data = response.json()
    assert data["status"] == "partial"
    assert data["data"]["services"]["database"] == "down"
    assert any(w["code"] == "DB_UNAVAILABLE" for w in data["warnings"])


@pytest.mark.asyncio
async def test_health_empty_graph_and_stale_prices_are_flagged(async_client: AsyncClient) -> None:
    p1, p2, p3 = _patches(_engine(), _store(0), date.today() - timedelta(days=30))
    with p1, p2, p3:
        response = await async_client.get("/v1/health")

    data = response.json()
    assert data["data"]["services"]["graph"] == "down"
    assert data["data"]["services"]["prices"] == "stale"
    codes = {w["code"] for w in data["warnings"]}
    assert {"GRAPH_EMPTY", "PRICES_STALE"} <= codes


@pytest.mark.asyncio
async def test_health_propagates_request_id(async_client: AsyncClient) -> None:
    custom_id = "health-check-trace-123"
    p1, p2, p3 = _patches(_engine(), _store(2), date.today())
    with p1, p2, p3:
        response = await async_client.get("/v1/health", headers={"X-Request-ID": custom_id})

    assert response.headers.get("X-Request-ID") == custom_id
    assert response.json()["request_id"] == custom_id
