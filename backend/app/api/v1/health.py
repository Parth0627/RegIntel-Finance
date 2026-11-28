import asyncio
import logging
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import text

from app.api.deps_auth import OptionalUser, public
from app.core.config import get_settings
from app.core.envelope import ResponseEnvelope, create_envelope
from app.db.session import async_engine, sync_session_factory
from app.services.m1_graph.graph_store import get_graph_store

router = APIRouter(tags=["Health"])
logger = logging.getLogger("regintel.health")

# Prices older than this many calendar days are reported as stale
PRICE_STALE_AFTER_DAYS = 5


def _latest_price_date() -> date | None:
    from app.services.market.price_refresh import latest_real_bar_date

    session = sync_session_factory()
    try:
        return latest_real_bar_date(session)
    finally:
        session.close()


@router.get(
    "/health", response_model=ResponseEnvelope[dict[str, Any]], dependencies=[Depends(public)]
)
async def get_health(caller: OptionalUser) -> ResponseEnvelope[dict[str, Any]]:
    """Checks what this deployment actually runs on.

    - database: the configured SQLAlchemy database (SQLite in this project) answers a query
    - graph: the in-memory company graph is loaded (it is rebuilt when the API starts)
    - prices: the newest stored end-of-day price
    - llm: whether summary and chat calls to an LLM are enabled (keys present) or off
    """
    settings = get_settings()
    services: dict[str, str] = {}
    details: dict[str, Any] = {}
    warnings: list[dict[str, str]] = []

    # 1. Database
    try:
        async with asyncio.timeout(2):
            async with async_engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        services["database"] = "up"
    except Exception as exc:
        services["database"] = "down"
        logger.error("Health check failed for database: %s", exc)
        warnings.append({"code": "DB_UNAVAILABLE", "message": f"Database check failed: {exc}"})
    details["database"] = {"engine": async_engine.dialect.name}

    # 2. In-memory company graph
    store = get_graph_store()
    nodes = len(getattr(store, "_nodes", {}) or {})
    edges = len(getattr(store, "_edges", {}) or {})
    services["graph"] = "up" if nodes > 0 else "down"
    details["graph"] = {"store": type(store).__name__, "nodes": nodes, "edges": edges}
    if nodes == 0:
        warnings.append(
            {
                "code": "GRAPH_EMPTY",
                "message": "The company graph has no nodes; restart the API to rebuild it.",
            }
        )

    # 3. Price data freshness
    try:
        latest = await asyncio.to_thread(_latest_price_date)
        age = (date.today() - latest).days if latest else None
        services["prices"] = "up" if age is not None and age <= PRICE_STALE_AFTER_DAYS else "stale"
        details["prices"] = {
            "latest_close": latest.isoformat() if latest else None,
            "age_days": age,
        }
        if services["prices"] == "stale":
            warnings.append(
                {
                    "code": "PRICES_STALE",
                    "message": f"Newest stored price is {latest or 'missing'}.",
                }
            )
    except Exception as exc:
        services["prices"] = "down"
        logger.error("Health check failed for prices: %s", exc)
        warnings.append({"code": "PRICES_UNAVAILABLE", "message": f"Price check failed: {exc}"})

    # 4. LLM calls: informational, "off" is a valid configuration
    providers = [
        name
        for name, key in (("groq", settings.GROQ_API_KEY), ("gemini", settings.GEMINI_API_KEY))
        if key
    ]
    services["llm"] = "on" if providers else "off"
    details["llm"] = {"providers": providers, "fallback": "template summaries and glossary answers"}

    required = ("database", "graph", "prices")
    all_ok = all(services[k] == "up" for k in required)
    any_ok = any(services[k] == "up" for k in required)
    status_code = "ok" if all_ok else ("partial" if any_ok else "error")

    if caller is None or not caller.is_admin:
        # Public view: overall status only; component details and warnings are for admins
        return create_envelope(
            status=status_code,
            data={"status": "healthy" if all_ok else "degraded"},
            warnings=[],
        )

    return create_envelope(
        status=status_code,
        data={
            "status": "healthy" if all_ok else "degraded",
            "services": services,
            "details": details,
        },
        warnings=warnings,
    )
