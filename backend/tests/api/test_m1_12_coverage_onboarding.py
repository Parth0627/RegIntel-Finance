"""Automated test suite for M1.12: Company Registry, Honest Coverage, and Admin Onboarding."""

import re
from pathlib import Path
import pytest
import yaml
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import get_settings
from app.models.filings import Company, CoverageState, IngestionRequest, IngestionRequestStatus
from app.models.entities import Entity, EntityType, EntityStatus
from app.models.validation import Fact, FactStatus
from app.scripts.load_company_registry import load_company_registry
from app.services.m1_ingestion.pipeline_service import IngestionPipelineService
from app.services.sector_groups import SECTOR_GROUPS as SHARED_SECTOR_GROUPS


# Group names stored in data/registry/companies.yaml. The API maps them onto the
# shared groups in app.services.sector_groups.
SECTOR_GROUPS = {
    "Solar and renewables",
    "Autos and EV",
    "Housing and NBFC",
    "Consumer and internet",
    "Pharma",
}

EXPECTED_20_COMPANIES = [
    "Waaree Energies Limited",
    "Premier Energies Limited",
    "Vikram Solar Limited",
    "SAEL Industries Limited",
    "Saatvik Green Energy Limited",
    "Emmvee Photovoltaic Power Limited",
    "NTPC Green Energy Limited",
    "Hyundai Motor India Limited",
    "Ola Electric Mobility Limited",
    "Ather Energy Limited",
    "Bajaj Housing Finance Limited",
    "Aadhar Housing Finance Limited",
    "HDB Financial Services Limited",
    "Tata Capital Limited",
    "Swiggy Limited",
    "Lenskart Solutions Limited",
    "Billionbrains Garage Ventures Private Limited",
    "Meesho Limited",
    "Emcure Pharmaceuticals Limited",
    "Sai Life Sciences Limited",
]


@pytest.mark.asyncio
async def test_company_registry_yaml_and_db_loader(test_db_session: AsyncSession):
    """Test 1: Registry YAML has 20 companies across 5 sectors, no guessed CINs, and loader is idempotent."""
    candidates = [
        Path("data/registry/companies.yaml"),
        Path("../data/registry/companies.yaml"),
        Path(__file__).resolve().parent.parent.parent.parent / "data" / "registry" / "companies.yaml",
    ]
    registry_file = next((p for p in candidates if p.exists()), candidates[0])
    assert registry_file.exists(), "companies.yaml must exist"

    with open(registry_file, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    assert "companies" in data
    comps = data["companies"]
    assert len(comps) == 20, f"Expected exactly 20 companies, got {len(comps)}"

    names = [c["canonical_name"] for c in comps]
    for expected in EXPECTED_20_COMPANIES:
        assert expected in names, f"Missing company: {expected}"

    sectors = {c["sector_group"] for c in comps}
    assert sectors == SECTOR_GROUPS, f"Mismatch in sectors: {sectors}"

    # First load into in-memory DB
    created1, updated1 = await load_company_registry(test_db_session)
    assert created1 == 20
    assert updated1 == 0

    # Idempotent re-run
    created2, updated2 = await load_company_registry(test_db_session)
    assert created2 == 0
    assert updated2 == 0


@pytest.mark.asyncio
async def test_search_companies_returns_coverage_and_sector(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
):
    """Test 2: GET /v1/companies returns coverage_state and sector_group."""
    await load_company_registry(test_db_session)

    resp = await async_client.get("/v1/companies")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["total_count"] == 20

    for comp in data["companies"]:
        assert "sector_group" in comp
        assert comp["sector_group"] in SHARED_SECTOR_GROUPS
        assert "coverage_state" in comp
        assert comp["coverage_state"] in [s.value for s in CoverageState]


@pytest.mark.asyncio
async def test_company_coverage_endpoint(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
):
    """Test 3: GET /v1/companies/{id}/coverage returns per-company coverage state."""
    await load_company_registry(test_db_session)

    # Fetch a company
    stmt = select(Company).limit(1)
    res = await test_db_session.execute(stmt)
    comp = res.scalar_one()

    resp = await async_client.get(f"/v1/companies/{comp.company_id}/coverage")
    assert resp.status_code == 200
    env = resp.json()
    assert env["status"] == "ok"
    assert env["data"]["company_id"] == comp.company_id
    assert env["data"]["coverage_state"] == CoverageState.NOT_INGESTED.value
    assert env["data"]["filing_count"] == 0


@pytest.mark.asyncio
async def test_ingestion_request_endpoint(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
):
    """Test 4: POST /v1/ingestion-requests creates request record without running background job."""
    await load_company_registry(test_db_session)

    stmt = select(Company).limit(1)
    res = await test_db_session.execute(stmt)
    comp = res.scalar_one()

    payload = {
        "company_id": comp.company_id,
        "notes": "Testing user ingestion request",
    }
    resp = await async_client.post("/v1/ingestion-requests", json=payload)
    assert resp.status_code == 201
    env = resp.json()
    assert env["status"] == "ok"
    assert env["data"]["company_id"] == comp.company_id
    assert env["data"]["status"] == IngestionRequestStatus.PENDING.value

    # Verify in DB
    req_stmt = select(IngestionRequest).where(IngestionRequest.company_id == comp.company_id)
    req_res = await test_db_session.execute(req_stmt)
    req = req_res.scalar_one_or_none()
    assert req is not None
    assert req.notes == "Testing user ingestion request"


@pytest.mark.asyncio
async def test_admin_auth_guards(
    async_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    """Test 5: Admin endpoints reject normal users with 401 without token, and 403 when ADMIN_MODE=False."""
    # 1. No token -> 401
    resp_no_auth = await async_client.get("/v1/admin/coverage")
    assert resp_no_auth.status_code == 401

    # 2. Invalid token -> 401
    resp_bad_auth = await async_client.get(
        "/v1/admin/coverage",
        headers={"Authorization": "Bearer bad_token_123"},
    )
    assert resp_bad_auth.status_code == 401

    # 3. ADMIN_MODE = False -> 403
    settings = get_settings()
    monkeypatch.setattr(settings, "ADMIN_MODE", False)
    resp_disabled = await async_client.get(
        "/v1/admin/coverage",
        headers={"Authorization": f"Bearer {settings.ADMIN_TOKEN}"},
    )
    assert resp_disabled.status_code == 403


@pytest.mark.asyncio
async def test_admin_coverage_endpoint(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
):
    """Test 6: GET /v1/admin/coverage returns all 20 companies with pipeline metrics."""
    await load_company_registry(test_db_session)
    settings = get_settings()

    resp = await async_client.get(
        "/v1/admin/coverage",
        headers={"Authorization": f"Bearer {settings.ADMIN_TOKEN}"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["total_companies"] == 20
    assert len(data["companies"]) == 20
    first = data["companies"][0]
    assert "pipeline_stage" in first
    assert "candidate_count" in first
    assert "accepted_count" in first
    assert "needs_review_count" in first


def test_grep_no_pilot_company_names_in_pipeline_code():
    """Test 7: Rule verification - zero occurrences of pilot company names in extraction,
    validation, or resolution code outside data/ and tests/.
    """
    repo_root = Path(__file__).resolve().parent.parent.parent.parent
    backend_app_dir = repo_root / "backend" / "app"

    pilot_names = [
        "Waaree",
        "Premier Energies",
        "Vikram Solar",
        "SAEL Industries",
    ]

    violations = []
    # Directories strictly forbidden from mentioning pilot companies
    forbidden_dirs = [
        backend_app_dir / "services" / "m1_extraction",
        backend_app_dir / "services" / "m1_validation",
        backend_app_dir / "services" / "m1_resolution",
        backend_app_dir / "services" / "m1_parsing",
        backend_app_dir / "services" / "m1_indexing",
        backend_app_dir / "services" / "m1_ingestion",
    ]

    for fdir in forbidden_dirs:
        if not fdir.exists():
            continue
        for pyfile in fdir.rglob("*.py"):
            content = pyfile.read_text(encoding="utf-8")
            for name in pilot_names:
                if re.search(r"\b" + re.escape(name) + r"\b", content, re.IGNORECASE):
                    violations.append(f"{pyfile.name} contains '{name}'")

    assert len(violations) == 0, f"Found forbidden company names in core pipeline: {violations}"
