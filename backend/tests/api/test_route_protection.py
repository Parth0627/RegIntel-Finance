"""Every /v1 route has exactly one access level, and it matches the approved table.

The test reads the live route table, so a new route without a guard (or with an unexpected
one) fails here until it is added to EXPECTED.
"""

import re

import pytest
from fastapi.routing import APIRoute
from httpx import ASGITransport, AsyncClient

from app.api import deps_auth
from app.main import app
from tests.conftest import user_auth_headers

PUBLIC, USER, ADMIN = "PUBLIC", "USER", "ADMIN"

EXPECTED: dict[tuple[str, str], str] = {
    # Admin console and review
    ("GET", "/v1/admin/coverage"): ADMIN,
    ("GET", "/v1/admin/glossary/terms"): ADMIN,
    ("PATCH", "/v1/admin/glossary/terms/{term_id}"): ADMIN,
    ("POST", "/v1/admin/glossary/terms/{term_id}/approve"): ADMIN,
    ("POST", "/v1/admin/glossary/terms/{term_id}/reject"): ADMIN,
    ("GET", "/v1/admin/glossary/unknown-terms"): ADMIN,
    ("POST", "/v1/admin/glossary/unknown-terms/{unknown_term_id}/draft"): ADMIN,
    ("POST", "/v1/admin/ingest"): ADMIN,
    ("GET", "/v1/admin/ingestion-requests"): ADMIN,
    ("POST", "/v1/admin/market/refresh"): ADMIN,
    ("GET", "/v1/admin/market/runs"): ADMIN,
    ("GET", "/v1/admin/network-status"): ADMIN,
    ("GET", "/v1/admin/terms/feedback"): ADMIN,
    ("GET", "/v1/admin/terms/usage"): ADMIN,
    ("GET", "/v1/admin/users"): ADMIN,
    ("GET", "/v1/admin/users/{user_id}"): ADMIN,
    ("PATCH", "/v1/admin/users/{user_id}"): ADMIN,
    ("DELETE", "/v1/admin/users/{user_id}"): ADMIN,
    ("POST", "/v1/admin/users/{user_id}/unlock"): ADMIN,
    ("POST", "/v1/admin/users/{user_id}/sign-out"): ADMIN,
    ("POST", "/v1/admin/users/{user_id}/verify-email"): ADMIN,
    ("POST", "/v1/admin/users/{user_id}/send-code"): ADMIN,
    ("GET", "/v1/review/items"): ADMIN,
    ("GET", "/v1/review/items/{review_id}"): ADMIN,
    ("POST", "/v1/review/items/{review_id}/decision"): ADMIN,
    ("POST", "/v1/review/sync"): ADMIN,
    # Pipeline writes, jobs and internal views
    ("POST", "/v1/filings"): ADMIN,
    ("POST", "/v1/filings/json"): ADMIN,
    ("POST", "/v1/filings/{version_id}/parse"): ADMIN,
    ("POST", "/v1/filings/{version_id}/index"): ADMIN,
    ("POST", "/v1/filings/{version_id}/extract"): ADMIN,
    ("POST", "/v1/filings/{version_id}/validate"): ADMIN,
    ("POST", "/v1/entities/resolve"): ADMIN,
    ("POST", "/v1/entities/merge"): ADMIN,
    ("GET", "/v1/entity-aliases"): ADMIN,
    ("POST", "/v1/entity-aliases/{alias_id}/approve"): ADMIN,
    ("GET", "/v1/extraction-runs/{run_id}"): ADMIN,
    ("GET", "/v1/facts/{fact_id}/validation"): ADMIN,
    ("GET", "/v1/jobs/{job_id}"): ADMIN,
    ("GET", "/v1/debug/search"): ADMIN,
    # Auth
    ("POST", "/v1/auth/register"): PUBLIC,
    ("POST", "/v1/auth/login"): PUBLIC,
    ("POST", "/v1/auth/refresh"): PUBLIC,
    ("POST", "/v1/auth/logout"): PUBLIC,
    ("POST", "/v1/auth/verify-email"): PUBLIC,
    ("POST", "/v1/auth/resend-code"): PUBLIC,
    ("POST", "/v1/auth/forgot-password"): PUBLIC,
    ("POST", "/v1/auth/reset-password/verify"): PUBLIC,
    ("POST", "/v1/auth/reset-password"): PUBLIC,
    ("GET", "/v1/auth/me"): USER,
    ("PATCH", "/v1/auth/me"): USER,
    ("DELETE", "/v1/auth/me"): USER,
    ("POST", "/v1/auth/change-password"): USER,
    # Public reads
    ("GET", "/v1/health"): PUBLIC,
    ("GET", "/v1/companies"): PUBLIC,
    ("GET", "/v1/companies/{company_id}/coverage"): PUBLIC,
    ("GET", "/v1/companies/{company_id}/facts"): PUBLIC,
    ("GET", "/v1/companies/{company_id}/graph"): PUBLIC,
    ("POST", "/v1/compare"): PUBLIC,
    ("GET", "/v1/compare/prices"): PUBLIC,
    ("GET", "/v1/compare/shareholding"): PUBLIC,
    ("GET", "/v1/entities/{entity_id}"): PUBLIC,
    ("GET", "/v1/evidence/{evidence_id}"): PUBLIC,
    ("GET", "/v1/evidence/{evidence_id}/page-image"): PUBLIC,
    ("GET", "/v1/filings/{version_id}"): PUBLIC,
    ("GET", "/v1/filings/{version_id}/pdf"): PUBLIC,
    ("GET", "/v1/filings/{version_id}/pages/{n}"): PUBLIC,
    ("GET", "/v1/filings/{version_id}/tables/{table_id}"): PUBLIC,
    ("GET", "/v1/glossary"): PUBLIC,
    ("GET", "/v1/glossary/{term_id}"): PUBLIC,
    ("GET", "/v1/instruments"): PUBLIC,
    ("GET", "/v1/instruments/{instrument_id}"): PUBLIC,
    ("GET", "/v1/market/movers"): PUBLIC,
    ("GET", "/v1/market/overview"): PUBLIC,
    ("GET", "/v1/market/sectors"): PUBLIC,
    ("GET", "/v1/market/status"): PUBLIC,
    ("GET", "/v1/terms"): PUBLIC,
    ("GET", "/v1/terms/{term_id}"): PUBLIC,
    ("POST", "/v1/terms/example"): PUBLIC,
    ("GET", "/v1/terms/{term_id}/example-options"): PUBLIC,
    # Signed-in: AI features, portfolios, chat history, requests
    ("POST", "/v1/compare/summary"): USER,
    ("GET", "/v1/instruments/{instrument_id}/summary"): USER,
    ("POST", "/v1/chat/query"): USER,
    ("POST", "/v1/terms/chat"): USER,
    ("POST", "/v1/terms/explain"): USER,
    ("GET", "/v1/terms/chat/sessions"): USER,
    ("DELETE", "/v1/terms/chat/sessions"): USER,
    ("GET", "/v1/terms/chat/sessions/{session_id}"): USER,
    ("PATCH", "/v1/terms/chat/sessions/{session_id}"): USER,
    ("DELETE", "/v1/terms/chat/sessions/{session_id}"): USER,
    ("POST", "/v1/terms/chat/messages/{message_id}/feedback"): USER,
    ("POST", "/v1/ingestion-requests"): USER,
    ("GET", "/v1/portfolios"): USER,
    ("POST", "/v1/portfolios"): USER,
    ("GET", "/v1/portfolios/quote/lookup"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}"): USER,
    ("DELETE", "/v1/portfolios/{portfolio_id}"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/orders"): USER,
    ("POST", "/v1/portfolios/{portfolio_id}/orders"): USER,
    ("POST", "/v1/portfolios/{portfolio_id}/orders/preview"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/analytics"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/equity-curve"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/behaviour"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/attribution"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/decisions"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/export"): USER,
    ("POST", "/v1/portfolios/{portfolio_id}/debrief"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/debriefs"): USER,
    ("DELETE", "/v1/portfolios/{portfolio_id}/debriefs/{debrief_id}"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/goals"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/stress-test"): USER,
    ("GET", "/v1/portfolios/{portfolio_id}/report"): USER,
}


def _routes():
    for r in app.routes:
        if isinstance(r, APIRoute):
            yield r.path, r.methods, r.dependant
        elif hasattr(r, "effective_route_contexts"):
            for ctx in r.effective_route_contexts():
                yield ctx.path, ctx.methods, ctx.dependant


def _calls(dep) -> set:
    out = set()
    for sub in dep.dependencies:
        out.add(sub.call)
        out |= _calls(sub)
    return out


def _actual() -> dict[tuple[str, str], str]:
    found: dict[tuple[str, str], str] = {}
    for path, methods, dep in _routes():
        if not path.startswith("/v1"):
            continue
        calls = _calls(dep)
        levels = {
            name
            for name, fn in (
                (ADMIN, deps_auth.require_admin),
                (USER, deps_auth.require_user),
                (PUBLIC, deps_auth.public),
            )
            if fn in calls
        }
        if ADMIN in levels:
            level = ADMIN
        elif USER in levels:
            level = USER
        elif PUBLIC in levels:
            level = PUBLIC
        else:
            level = "NONE"
        if PUBLIC in levels and level != PUBLIC:
            level = "CONFLICT"
        for m in methods:
            found[(m, path)] = level
    return found


def test_every_route_has_the_approved_access_level() -> None:
    actual = _actual()
    unguarded = sorted(k for k, v in actual.items() if v in ("NONE", "CONFLICT"))
    assert not unguarded, f"Routes without exactly one access level: {unguarded}"
    unknown = sorted(set(actual) - set(EXPECTED))
    assert not unknown, f"Routes missing from the approved table: {unknown}"
    missing = sorted(set(EXPECTED) - set(actual))
    assert not missing, f"Approved routes that no longer exist: {missing}"
    wrong = {k: (actual[k], EXPECTED[k]) for k in EXPECTED if actual[k] != EXPECTED[k]}
    assert not wrong, f"Access level differs (actual, expected): {wrong}"


def _fill(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "x", path)


@pytest.fixture
async def bare_client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client


@pytest.mark.parametrize("method,path", sorted(k for k, v in EXPECTED.items() if v != PUBLIC))
async def test_protected_routes_reject_anonymous(
    bare_client: AsyncClient, method: str, path: str
) -> None:
    res = await bare_client.request(method, _fill(path))
    assert res.status_code == 401, (method, path, res.status_code)
    assert res.json()["status"] == "error"


@pytest.mark.parametrize("method,path", sorted(k for k, v in EXPECTED.items() if v == ADMIN))
async def test_admin_routes_reject_customers(
    bare_client: AsyncClient, method: str, path: str
) -> None:
    res = await bare_client.request(method, _fill(path), headers=user_auth_headers("customer-1"))
    assert res.status_code == 403, (method, path, res.status_code)
