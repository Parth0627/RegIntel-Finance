from decimal import Decimal
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Entity, EntityStatus, EntityType
from app.models.filings import Company, Document, DocumentVersion, FilingType
from app.models.validation import Fact, FactStatus
from app.repositories.filings_repository import FilingsRepository
from app.scripts.seed_pilot_metrics import seed_pilot_metrics
from app.services.m1_ingestion.storage import LocalFileSystemStorage


@pytest.fixture
async def pilot_seeded_data(test_db_session: AsyncSession):
    """Seeds pilot companies, filings, and validated annual consolidated metrics."""
    fact_ids = await seed_pilot_metrics(test_db_session)
    return fact_ids


@pytest.mark.asyncio
async def test_search_companies_and_covered_filings(
    async_client: AsyncClient,
    pilot_seeded_data: list[str],
):
    """Test GET /v1/companies searches companies and lists covered regulatory filings."""
    # 1. Search all companies
    resp = await async_client.get("/v1/companies")
    assert resp.status_code == 200
    env = resp.json()
    assert env["status"] == "ok"
    data = env["data"]
    assert data["total_count"] >= 2
    names = [c["canonical_name"] for c in data["companies"]]
    assert "Waaree Energies Limited" in names
    assert "Premier Energies Limited" in names

    # 2. Search by query (CIN)
    resp_cin = await async_client.get("/v1/companies?query=U29299MH1990PLC059468")
    assert resp_cin.status_code == 200
    data_cin = resp_cin.json()["data"]
    assert data_cin["total_count"] == 1
    assert data_cin["companies"][0]["canonical_name"] == "Waaree Energies Limited"
    assert len(data_cin["companies"][0]["covered_filings"]) >= 1
    filing = data_cin["companies"][0]["covered_filings"][0]
    assert filing["filing_type"] == "DRHP"
    assert filing["version_label"] == "DRHP-2024"


@pytest.mark.asyncio
async def test_acceptance_i1_and_i3_pilot_facts_and_evidence(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
    pilot_seeded_data: list[str],
):
    """I1 & I3: Facts endpoint returns accepted facts with resolving evidence;
    Revenue and PAT for 2 companies for FY2024 consolidated are present.
    """
    filing_repo = FilingsRepository(test_db_session)
    waaree = await filing_repo.get_company_by_cin("U29299MH1990PLC059468")
    premier = await filing_repo.get_company_by_cin("U40106TG1995PLC019749")
    assert waaree is not None
    assert premier is not None

    # Check Waaree facts
    resp_w = await async_client.get(f"/v1/companies/{waaree.company_id}/facts")
    assert resp_w.status_code == 200
    env_w = resp_w.json()
    assert env_w["status"] == "ok"
    assert "v1.0" in env_w["corpus_version"]
    assert env_w["as_of"] is not None
    facts_w = env_w["data"]["facts"]
    assert len(facts_w) >= 2

    # Verify Revenue and PAT for Waaree
    metrics_w = {f["relation"]: f for f in facts_w}
    assert "REVENUE_FROM_OPERATIONS" in metrics_w
    assert "PAT_NET_PROFIT" in metrics_w
    assert Decimal(str(metrics_w["REVENUE_FROM_OPERATIONS"]["value_numeric"])) == Decimal(
        "11398.33"
    )
    assert Decimal(str(metrics_w["PAT_NET_PROFIT"]["value_numeric"])) == Decimal("1274.38")
    assert metrics_w["REVENUE_FROM_OPERATIONS"]["period"] == "FY2024"
    assert metrics_w["REVENUE_FROM_OPERATIONS"]["basis"] == "consolidated"

    # Verify evidence resolution (I1)
    for fact in facts_w:
        assert len(fact["evidence_ids"]) >= 1
        ev_id = fact["evidence_ids"][0]
        ev_resp = await async_client.get(f"/v1/evidence/{ev_id}")
        assert ev_resp.status_code == 200
        ev_data = ev_resp.json()["data"]
        assert ev_data["evidence_id"] == ev_id
        assert ev_data["page"] >= 1
        assert len(ev_data["quote"]) > 10

    # Check Premier facts
    resp_p = await async_client.get(f"/v1/companies/{premier.company_id}/facts")
    assert resp_p.status_code == 200
    facts_p = resp_p.json()["data"]["facts"]
    assert len(facts_p) >= 2

    metrics_p = {f["relation"]: f for f in facts_p}
    assert "REVENUE_FROM_OPERATIONS" in metrics_p
    assert "PAT_NET_PROFIT" in metrics_p
    assert Decimal(str(metrics_p["REVENUE_FROM_OPERATIONS"]["value_numeric"])) == Decimal("3143.79")
    assert Decimal(str(metrics_p["PAT_NET_PROFIT"]["value_numeric"])) == Decimal("231.36")
    assert metrics_p["REVENUE_FROM_OPERATIONS"]["period"] == "FY2024"
    assert metrics_p["REVENUE_FROM_OPERATIONS"]["basis"] == "consolidated"


@pytest.mark.asyncio
async def test_acceptance_i2_evidence_detail_and_404_path(
    async_client: AsyncClient,
    pilot_seeded_data: list[str],
):
    """I2: Opening evidence returns correct page and quote; missing evidence returns 404."""
    # 1. 404 on invalid ID
    resp_404 = await async_client.get("/v1/evidence/ev-non-existent-999")
    assert resp_404.status_code == 404
    err_body = resp_404.json()
    assert err_body["status"] == "error"
    assert err_body["data"]["error_code"] == "EVIDENCE_NOT_FOUND"

    # 2. Valid evidence resolution
    resp_companies = await async_client.get("/v1/companies?query=Waaree")
    comp_id = resp_companies.json()["data"]["companies"][0]["company_id"]
    facts_resp = await async_client.get(f"/v1/companies/{comp_id}/facts")
    revenue_facts = [
        f for f in facts_resp.json()["data"]["facts"] if f["relation"] == "REVENUE_FROM_OPERATIONS"
    ]
    ev_id = revenue_facts[0]["evidence_ids"][0]

    ev_resp = await async_client.get(f"/v1/evidence/{ev_id}")
    assert ev_resp.status_code == 200
    ev_data = ev_resp.json()["data"]
    assert ev_data["evidence_id"] == ev_id
    assert ev_data["page"] == 84
    assert "11,398.33" in ev_data["quote"]
    assert f"/v1/filings/{ev_data['version_id']}/pdf#page=84" in ev_data["pdf_url"]


@pytest.mark.asyncio
async def test_only_accepted_facts_leak_out(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
):
    """Verify that CANDIDATE, NEEDS_REVIEW, and REJECTED facts never leak out publicly."""
    company = Company(
        company_id="co-filter-test",
        canonical_name="Filter Test Solar Limited",
        cin="U12345MH2020PLC999999",
        sector="Solar",
    )
    test_db_session.add(company)
    doc = Document(
        document_id="doc-filter-test",
        company_id=company.company_id,
        filing_type=FilingType.DRHP,
        title="DRHP 2024",
        source_url="https://sebi.gov.in/filter-test.pdf",
    )
    test_db_session.add(doc)
    ver = DocumentVersion(
        version_id="ver-filter-test",
        document_id=doc.document_id,
        sha256="abc123456789",
        version_label="v1",
        storage_ref="test/doc.pdf",
        byte_size=1024,
    )
    test_db_session.add(ver)

    # Add 1 ACCEPTED fact and 2 non-accepted facts
    fact_acc = Fact(
        fact_id="fact-acc-01",
        version_id=ver.version_id,
        relation_type="OWNS",
        fact_key="fk_acc_01",
        status=FactStatus.ACCEPTED,
        value_numeric=Decimal("51.00"),
        unit="%",
    )
    fact_rev = Fact(
        fact_id="fact-rev-02",
        version_id=ver.version_id,
        relation_type="OWNS",
        fact_key="fk_rev_02",
        status=FactStatus.NEEDS_REVIEW,
        value_numeric=Decimal("49.00"),
        unit="%",
    )
    fact_rej = Fact(
        fact_id="fact-rej-03",
        version_id=ver.version_id,
        relation_type="OWNS",
        fact_key="fk_rej_03",
        status=FactStatus.REJECTED,
        value_numeric=Decimal("10.00"),
        unit="%",
    )
    test_db_session.add_all([fact_acc, fact_rev, fact_rej])
    await test_db_session.commit()

    # Public call: only ACCEPTED returned
    resp = await async_client.get(f"/v1/companies/{company.company_id}/facts")
    assert resp.status_code == 200
    facts = resp.json()["data"]["facts"]
    assert len(facts) == 1
    assert facts[0]["fact_id"] == "fact-acc-01"

    # Admin call with include_all=true: all returned
    resp_admin = await async_client.get(
        f"/v1/companies/{company.company_id}/facts?include_all=true"
    )
    assert resp_admin.status_code == 200
    all_facts = resp_admin.json()["data"]["facts"]
    assert len(all_facts) == 3


@pytest.mark.asyncio
async def test_acceptance_i4_conflict_and_superseded_warnings(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
):
    """I4: Conflicting versions surface envelope warning rather than a silent choice."""
    company = Company(
        company_id="co-warn-test",
        canonical_name="Warning Test Power Limited",
        cin="U99999MH2021PLC888888",
        sector="Power",
    )
    test_db_session.add(company)
    doc = Document(
        document_id="doc-warn-test",
        company_id=company.company_id,
        filing_type=FilingType.DRHP,
        title="DRHP 2024",
        source_url="https://sebi.gov.in/warn-test.pdf",
    )
    test_db_session.add(doc)

    ver1 = DocumentVersion(
        version_id="ver-warn-v1",
        document_id=doc.document_id,
        sha256="hash_warn_v1",
        version_label="v1",
        storage_ref="test/v1.pdf",
        byte_size=1024,
    )
    ver2 = DocumentVersion(
        version_id="ver-warn-v2",
        document_id=doc.document_id,
        sha256="hash_warn_v2",
        version_label="v2",
        storage_ref="test/v2.pdf",
        byte_size=1024,
        supersedes_version_id=ver1.version_id,
    )
    test_db_session.add_all([ver1, ver2])

    ent = Entity(
        entity_id="ent-warn-sub",
        canonical_name="Warning Test Power Limited",
        entity_type=EntityType.COMPANY,
        status=EntityStatus.APPROVED,
    )
    test_db_session.add(ent)

    # Add two facts with differing values for same period and basis
    fact1 = Fact(
        fact_id="fact-conf-01",
        version_id=ver1.version_id,
        subject_entity_id=ent.entity_id,
        relation_type="REVENUE_FROM_OPERATIONS",
        fact_key="fk_conf_01",
        status=FactStatus.ACCEPTED,
        value_numeric=Decimal("500.00"),
        unit="INR Crore",
        period="FY2024",
        basis="consolidated",
    )
    fact2 = Fact(
        fact_id="fact-conf-02",
        version_id=ver2.version_id,
        subject_entity_id=ent.entity_id,
        relation_type="REVENUE_FROM_OPERATIONS",
        fact_key="fk_conf_02",
        status=FactStatus.ACCEPTED,
        value_numeric=Decimal("550.00"),
        unit="INR Crore",
        period="FY2024",
        basis="consolidated",
    )
    test_db_session.add_all([fact1, fact2])
    await test_db_session.commit()

    resp = await async_client.get(f"/v1/companies/{company.company_id}/facts")
    assert resp.status_code == 200
    env = resp.json()
    warning_codes = [w["code"] for w in env["warnings"]]
    assert "CONFLICTING_VALUES" in warning_codes
    assert "SUPERSEDED_VERSION" in warning_codes

    facts = env["data"]["facts"]
    assert any(f["conflict"] is True for f in facts)
    assert any(f["superseded_by"] == "ver-warn-v2" for f in facts)


@pytest.mark.asyncio
async def test_pdf_endpoint_range_requests(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
):
    """Verify HTTP Range requests on /v1/filings/{version_id}/pdf return 206 Partial Content."""
    import hashlib

    # Create a dummy PDF binary in storage
    storage = LocalFileSystemStorage()
    content = b"%PDF-1.4 test document content for byte range streaming verification 1234567890"
    file_hash = hashlib.sha256(content).hexdigest()
    storage_ref = await storage.store(content, file_hash)

    doc = Document(
        document_id="doc-range-01",
        company_id="co-range",
        filing_type=FilingType.DRHP,
        title="Test PDF Doc",
        source_url="https://sebi.gov.in/range-test.pdf",
    )
    test_db_session.add(doc)
    ver = DocumentVersion(
        version_id="ver-range-pdf-01",
        document_id=doc.document_id,
        sha256=file_hash,
        version_label="v1",
        storage_ref=storage_ref,
        byte_size=len(content),
    )
    test_db_session.add(ver)
    await test_db_session.commit()

    # 1. Full request: 200 OK
    resp_full = await async_client.get(f"/v1/filings/{ver.version_id}/pdf")
    assert resp_full.status_code == 200
    assert resp_full.headers["Accept-Ranges"] == "bytes"

    # 2. Byte range request: 206 Partial Content
    resp_range = await async_client.get(
        f"/v1/filings/{ver.version_id}/pdf",
        headers={"Range": "bytes=0-15"},
    )
    assert resp_range.status_code == 206
    assert resp_range.headers["Accept-Ranges"] == "bytes"
    assert "bytes 0-15/" in resp_range.headers["Content-Range"]
    assert resp_range.content == content[:16]


@pytest.mark.asyncio
async def test_acceptance_i5_openapi_and_ts_client_generated():
    """I5: OpenAPI schema and TypeScript client are exported and committed."""
    repo_root = Path(__file__).resolve().parent.parent.parent.parent
    openapi_file = repo_root / "docs" / "openapi.json"
    ts_client_file = repo_root / "frontend" / "src" / "api" / "client.ts"

    assert openapi_file.exists(), "docs/openapi.json must exist"
    assert ts_client_file.exists(), "frontend/src/api/client.ts must exist"

    openapi_content = openapi_file.read_text(encoding="utf-8")
    assert "/v1/companies" in openapi_content
    assert "/v1/companies/{company_id}/facts" in openapi_content
    assert "/v1/evidence/{evidence_id}" in openapi_content

    ts_content = ts_client_file.read_text(encoding="utf-8")
    assert "export class RegIntelApiClient" in ts_content
    assert "searchCompanies" in ts_content
    assert "getCompanyFacts" in ts_content
    assert "getEvidence" in ts_content


@pytest.mark.asyncio
async def test_premier_energies_relation_facts_formatting_and_validation(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
    pilot_seeded_data: list[str],
):
    """Regression test: Premier Energies relation facts expose <subject> <relation> <object>
    with mention texts and RELATION_SUPPORT & ENTITY_EVIDENCE validation checks pass.
    """
    from app.services.m1_validation.checks import check_entity_evidence, check_relation_support

    # 1. Fetch Premier Energies company
    resp = await async_client.get("/v1/companies?query=U40106TG1995PLC019749")
    assert resp.status_code == 200
    comp = resp.json()["data"]["companies"][0]
    premier_id = comp["company_id"]

    # 2. Fetch facts
    facts_resp = await async_client.get(f"/v1/companies/{premier_id}/facts")
    assert facts_resp.status_code == 200
    facts = facts_resp.json()["data"]["facts"]

    rel_facts = [f for f in facts if f["relation"] in ("PROMOTER_OF", "SUBSIDIARY_OF")]
    assert len(rel_facts) == 2, f"Expected 2 relation facts for Premier, got {len(rel_facts)}"

    for rf in rel_facts:
        assert rf["subject"], "Subject canonical name must be present"
        assert rf["relation"], "Relation type must be present"
        assert rf["object"] == "Premier Energies Limited", (
            "Object canonical name must be Premier Energies"
        )
        assert rf["subject_mention"], "Subject mention text must be populated"
        assert rf["object_mention"], "Object mention text must be populated"

        # Verify against evidence quote
        ev_id = rf["evidence_ids"][0]
        ev_resp = await async_client.get(f"/v1/evidence/{ev_id}")
        assert ev_resp.status_code == 200
        quote = ev_resp.json()["data"]["quote"]

        # RELATION_SUPPORT check
        rel_ok, rel_diag = check_relation_support(rf["relation"], quote)
        assert rel_ok is True, f"RELATION_SUPPORT failed for {rf['relation']}: {rel_diag}"

        # ENTITY_EVIDENCE check
        ent_ok, ent_diag = check_entity_evidence([rf["subject"]], [rf["object"]], quote)
        assert ent_ok is True, f"ENTITY_EVIDENCE failed for {rf['relation']}: {ent_diag}"


@pytest.mark.asyncio
async def test_premier_energies_graph_subgraph_projection(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
    pilot_seeded_data: list[str],
):
    """Regression test: verifies Premier Energies graph endpoint returns 3 nodes and 2 edges."""
    from app.services.m1_graph.graph_service import GraphService

    # Ensure projection is rebuilt / warmed
    await GraphService().rebuild_from_sql(test_db_session)

    resp = await async_client.get("/v1/companies?query=U40106TG1995PLC019749")
    comp = resp.json()["data"]["companies"][0]
    premier_id = comp["company_id"]

    graph_resp = await async_client.get(f"/v1/companies/{premier_id}/graph?hops=1")
    assert graph_resp.status_code == 200
    g_data = graph_resp.json()["data"]
    assert g_data["node_count"] == 3, f"Expected 3 nodes, got {g_data['node_count']}"
    assert g_data["edge_count"] == 2, f"Expected 2 edges, got {g_data['edge_count']}"
    edge_relations = {e["data"]["relation_type"] for e in g_data["edges"]}
    assert edge_relations == {"PROMOTER_OF", "SUBSIDIARY_OF"}


@pytest.mark.asyncio
async def test_pilot_companies_endpoint_returns_four_pilot_companies(
    async_client: AsyncClient,
    test_db_session: AsyncSession,
    pilot_seeded_data: list[str],
):
    """Verifies that GET /v1/companies lists all four pilot companies."""
    resp = await async_client.get("/v1/companies")
    assert resp.status_code == 200
    names = [c["canonical_name"] for c in resp.json()["data"]["companies"]]
    assert "Waaree Energies Limited" in names
    assert "Premier Energies Limited" in names
    assert "Vikram Solar Limited" in names
    assert "SAEL Industries Limited" in names
