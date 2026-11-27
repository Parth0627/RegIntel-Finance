import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.admin import router as admin_router
from app.api.v1.admin_users import router as admin_users_router
from app.api.v1.auth import router as auth_router
from app.api.v1.chat import router as chat_router
from app.api.v1.companies import router as companies_router
from app.api.v1.compare import router as compare_router
from app.api.v1.debug import router as debug_router
from app.api.v1.entities import router as entities_router
from app.api.v1.evidence import router as evidence_router
from app.api.v1.extraction import router as extraction_router
from app.api.v1.facts import router as facts_router
from app.api.v1.filings import router as filings_router
from app.api.v1.glossary import router as glossary_router
from app.api.v1.health import router as health_router
from app.api.v1.ingestion_requests import router as ingestion_requests_router
from app.api.v1.instruments import router as instruments_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.market import router as market_router
from app.api.v1.portfolios import router as portfolios_router
from app.api.v1.review import router as review_router
from app.api.v1.terms import router as terms_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import setup_logging
from app.core.middleware import RequestIdMiddleware
from app.services.auth.tokens import ensure_auth_config

settings = get_settings()

# Refuse to start outside development without a strong JWT_SECRET
ensure_auth_config()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan context for startup and shutdown routines."""
    setup_logging(settings.LOG_LEVEL)

    # Warm graph projection from canonical SQL on startup (skip during pytest runs)
    import sys
    if "pytest" not in sys.modules and not os.environ.get("PYTEST_CURRENT_TEST"):
        try:
            from app.db.session import async_session_factory
            from app.services.m1_graph.graph_service import GraphService

            async with async_session_factory() as session:
                await GraphService().rebuild_from_sql(session)
        except Exception as exc:
            import logging

            logging.getLogger("regintel.main").warning(
                "Startup graph projection warming skipped: %s", exc
            )

    # Daily EOD price refresh (startup catch-up + post-close run); opt-in via PRICE_REFRESH_ENABLED
    refresh_task = None
    if settings.PRICE_REFRESH_ENABLED and "pytest" not in sys.modules:
        import asyncio

        from app.services.market.refresh_scheduler import run_scheduler

        refresh_task = asyncio.create_task(run_scheduler())

    yield

    if refresh_task is not None:
        refresh_task.cancel()


app = FastAPI(
    title="RegIntel Finance API",
    description="Evidence-Grounded Regulatory Filing Knowledge Graph & Financial Learning Platform",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# 1. CORS Middleware
app.add_middleware(
    CORSMiddleware,
    # Only configured origins; never "*" (the refresh cookie needs credentials)
    allow_origins=[o.strip() for o in settings.CORS_ALLOWED_ORIGINS.split(",") if o.strip() and o.strip() != "*"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)

# 2. Request ID & Logging Middleware
app.add_middleware(RequestIdMiddleware)

# 3. Centralized Exception Handlers (Always return shared envelope)
register_exception_handlers(app)

# 4. Include Versioned API Routers
app.include_router(health_router, prefix="/v1")
app.include_router(auth_router, prefix="/v1")
app.include_router(filings_router, prefix="/v1")
app.include_router(jobs_router, prefix="/v1")
app.include_router(extraction_router, prefix="/v1")
app.include_router(entities_router, prefix="/v1")
app.include_router(facts_router, prefix="/v1")
app.include_router(companies_router, prefix="/v1")
app.include_router(evidence_router, prefix="/v1")
app.include_router(review_router, prefix="/v1")
app.include_router(ingestion_requests_router, prefix="/v1")
app.include_router(admin_router, prefix="/v1")
app.include_router(admin_users_router, prefix="/v1")
# Internal debug search: development only (and admin only, see debug.py)
if settings.ENVIRONMENT == "development":
    app.include_router(debug_router, prefix="/v1")
app.include_router(compare_router, prefix="/v1")
app.include_router(instruments_router, prefix="/v1")
app.include_router(chat_router, prefix="/v1")
app.include_router(market_router, prefix="/v1")
app.include_router(portfolios_router, prefix="/v1")
app.include_router(glossary_router, prefix="/v1")
app.include_router(terms_router, prefix="/v1")
