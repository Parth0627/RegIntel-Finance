import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.errors import ConflictError, NotFoundError, register_exception_handlers
from app.core.middleware import RequestIdMiddleware


@pytest.fixture
def error_test_app() -> FastAPI:
    test_app = FastAPI()
    test_app.add_middleware(RequestIdMiddleware)
    register_exception_handlers(test_app)

    @test_app.get("/trigger-not-found")
    async def trigger_not_found() -> None:
        raise NotFoundError("Company with given CIN not found", code="CIN_NOT_FOUND")

    @test_app.get("/trigger-conflict")
    async def trigger_conflict() -> None:
        raise ConflictError("Filing with identical hash already registered", code="DUPLICATE_HASH")

    return test_app


@pytest.mark.asyncio
async def test_not_found_exception_handling(error_test_app: FastAPI) -> None:
    transport = ASGITransport(app=error_test_app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/trigger-not-found")

    assert response.status_code == 404
    data = response.json()
    assert data["status"] == "error"
    assert data["data"]["error_code"] == "CIN_NOT_FOUND"
    assert "CIN not found" in data["data"]["message"]
    assert "request_id" in data


@pytest.mark.asyncio
async def test_conflict_exception_handling(error_test_app: FastAPI) -> None:
    transport = ASGITransport(app=error_test_app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/trigger-conflict")

    assert response.status_code == 409
    data = response.json()
    assert data["status"] == "error"
    assert data["data"]["error_code"] == "DUPLICATE_HASH"
