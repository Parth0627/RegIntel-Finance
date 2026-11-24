import asyncio
import logging
from typing import Any

import redis.asyncio as aioredis
from fastapi import APIRouter
from neo4j import AsyncGraphDatabase
from sqlalchemy import text

from app.core.config import get_settings
from app.core.envelope import ResponseEnvelope, create_envelope
from app.db.session import async_engine

router = APIRouter(tags=["Health"])
logger = logging.getLogger("regintel.health")


@router.get("/health", response_model=ResponseEnvelope[dict[str, Any]])
async def get_health() -> ResponseEnvelope[dict[str, Any]]:
    """Checks database, Redis, and Neo4j connectivity and returns results within
    the shared envelope.
    """
    settings = get_settings()
    services: dict[str, str] = {
        "database": "down",
        "redis": "down",
        "neo4j": "down",
    }
    warnings: list[dict[str, str]] = []

    # 1. Check Database
    try:
        async with asyncio.timeout(0.5):
            async with async_engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
                services["database"] = "up"
    except Exception as exc:
        logger.error("Health check failed for Database: %s", exc)
        warnings.append({"code": "DB_UNAVAILABLE", "message": f"Database check failed: {exc}"})

    # 2. Check Redis
    try:
        async with asyncio.timeout(0.5):
            r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            pong = await r.ping()
            await r.aclose()
            if pong:
                services["redis"] = "up"
    except Exception as exc:
        logger.error("Health check failed for Redis: %s", exc)
        warnings.append({"code": "REDIS_UNAVAILABLE", "message": f"Redis check failed: {exc}"})

    # 3. Check Neo4j
    try:
        async with asyncio.timeout(0.5):
            driver = AsyncGraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
            )
            async with driver.session() as session:
                result = await session.run("RETURN 1 AS result")
                record = await result.single()
                if record and record["result"] == 1:
                    services["neo4j"] = "up"
            await driver.close()
    except Exception as exc:
        logger.error("Health check failed for Neo4j: %s", exc)
        warnings.append({"code": "NEO4J_UNAVAILABLE", "message": f"Neo4j check failed: {exc}"})

    # Determine overall status
    all_up = all(s == "up" for s in services.values())
    any_up = any(s == "up" for s in services.values())

    if all_up:
        status_code = "ok"
    elif any_up:
        status_code = "partial"
    else:
        status_code = "error"

    return create_envelope(
        status=status_code,
        data={
            "status": "healthy" if all_up else "degraded",
            "services": services,
        },
        warnings=warnings,
    )
