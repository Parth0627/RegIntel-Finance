from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_all_services_up(async_client: AsyncClient) -> None:
    """Verifies GET /v1/health when database, redis, and neo4j are healthy."""
    # Mock DB execute
    mock_engine = MagicMock()
    mock_conn = AsyncMock()
    mock_conn.execute = AsyncMock()
    mock_engine.connect.return_value.__aenter__.return_value = mock_conn

    # Mock Redis ping
    mock_redis = AsyncMock()
    mock_redis.ping = AsyncMock(return_value=True)

    # Mock Neo4j driver
    mock_driver = MagicMock()
    mock_driver.close = AsyncMock()
    mock_session = AsyncMock()
    mock_result = AsyncMock()
    mock_result.single = AsyncMock(return_value={"result": 1})
    mock_session.run = AsyncMock(return_value=mock_result)
    mock_session.__aenter__.return_value = mock_session
    mock_driver.session.return_value = mock_session

    with (
        patch("app.api.v1.health.async_engine", mock_engine),
        patch("app.api.v1.health.aioredis.from_url", return_value=mock_redis),
        patch("app.api.v1.health.AsyncGraphDatabase.driver", return_value=mock_driver),
    ):
        response = await async_client.get("/v1/health")

    assert response.status_code == 200
    data = response.json()
    assert data["schema_version"] == "1.0"
    assert data["status"] == "ok"
    assert data["data"]["status"] == "healthy"
    assert data["data"]["services"]["database"] == "up"
    assert data["data"]["services"]["redis"] == "up"
    assert data["data"]["services"]["neo4j"] == "up"
    assert "X-Request-ID" in response.headers
    assert response.headers["X-Request-ID"] == data["request_id"]


@pytest.mark.asyncio
async def test_health_degraded_service(async_client: AsyncClient) -> None:
    """Verifies GET /v1/health when database connection fails."""
    mock_engine = MagicMock()
    mock_engine.connect.side_effect = Exception("DB Connection refused")

    mock_redis = AsyncMock()
    mock_redis.ping = AsyncMock(return_value=True)

    mock_driver = MagicMock()
    mock_driver.close = AsyncMock()
    mock_session = AsyncMock()
    mock_result = AsyncMock()
    mock_result.single = AsyncMock(return_value={"result": 1})
    mock_session.run = AsyncMock(return_value=mock_result)
    mock_session.__aenter__.return_value = mock_session
    mock_driver.session.return_value = mock_session

    with (
        patch("app.api.v1.health.async_engine", mock_engine),
        patch("app.api.v1.health.aioredis.from_url", return_value=mock_redis),
        patch("app.api.v1.health.AsyncGraphDatabase.driver", return_value=mock_driver),
    ):
        response = await async_client.get("/v1/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "partial"
    assert data["data"]["services"]["database"] == "down"
    assert data["data"]["services"]["redis"] == "up"
    assert data["data"]["services"]["neo4j"] == "up"
    assert len(data["warnings"]) >= 1
    assert data["warnings"][0]["code"] == "DB_UNAVAILABLE"


@pytest.mark.asyncio
async def test_custom_request_id_header(async_client: AsyncClient) -> None:
    """Verifies that an incoming X-Request-ID is honored and echoed."""
    custom_id = "test-request-id-12345"

    mock_engine = MagicMock()
    mock_conn = AsyncMock()
    mock_engine.connect.return_value.__aenter__.return_value = mock_conn

    mock_redis = AsyncMock()
    mock_redis.ping = AsyncMock(return_value=True)

    mock_driver = MagicMock()
    mock_driver.close = AsyncMock()
    mock_session = AsyncMock()
    mock_result = AsyncMock()
    mock_result.single = AsyncMock(return_value={"result": 1})
    mock_session.run = AsyncMock(return_value=mock_result)
    mock_session.__aenter__.return_value = mock_session
    mock_driver.session.return_value = mock_session

    with (
        patch("app.api.v1.health.async_engine", mock_engine),
        patch("app.api.v1.health.aioredis.from_url", return_value=mock_redis),
        patch("app.api.v1.health.AsyncGraphDatabase.driver", return_value=mock_driver),
    ):
        response = await async_client.get("/v1/health", headers={"X-Request-ID": custom_id})

    assert response.headers.get("X-Request-ID") == custom_id
    data = response.json()
    assert data["request_id"] == custom_id
