import hashlib

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.filings import Company, DocumentVersion
from app.services.m1_ingestion.storage import get_storage_service

TINY_PDF_BYTES_1 = (
    b"%PDF-1.4\n1 0 obj\n<< /Title (Test Filing 1) >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"
)
TINY_PDF_BYTES_2 = (
    b"%PDF-1.4\n1 0 obj\n<< /Title (Test Filing 2 - Corrigendum) >>\nendobj\n"
    b"trailer\n<< /Root 1 0 R >>\n%%EOF\n"
)
TINY_PDF_BYTES_3 = (
    b"%PDF-1.4\n1 0 obj\n<< /Title (Test Filing 3 - Addendum) >>\nendobj\n"
    b"trailer\n<< /Root 1 0 R >>\n%%EOF\n"
)


@pytest.mark.asyncio
async def test_upload_valid_pdf(async_client: AsyncClient, test_db_session: AsyncSession) -> None:
    """Verifies standard valid PDF upload registration."""
    files = {"file": ("test_drhp.pdf", TINY_PDF_BYTES_1, "application/pdf")}
    data = {
        "company_name": "Waaree Energies Limited",
        "cin": "U29299MH1990PLC059468",
        "filing_type": "DRHP",
        "title": "Draft Red Herring Prospectus",
        "source_url": "https://sebi.gov.in/waaree-drhp.pdf",
        "version_label": "DRHP-2024",
    }
    response = await async_client.post("/v1/filings", files=files, data=data)

    assert response.status_code == 200
    res_json = response.json()
    assert res_json["status"] == "ok"
    assert res_json["schema_version"] == "1.0"
    payload = res_json["data"]
    assert payload["company_name"] == "Waaree Energies Limited"
    assert payload["cin"] == "U29299MH1990PLC059468"
    assert payload["filing_type"] == "DRHP"
    assert payload["sha256"] == hashlib.sha256(TINY_PDF_BYTES_1).hexdigest()
    assert payload["byte_size"] == len(TINY_PDF_BYTES_1)
    assert payload["status"] == "REGISTERED"


@pytest.mark.asyncio
async def test_duplicate_upload_idempotency(
    async_client: AsyncClient, test_db_session: AsyncSession
) -> None:
    """Acceptance Check B1: Uploading the same file twice yields one version row
    and one stored blob.
    """
    files1 = {"file": ("test.pdf", TINY_PDF_BYTES_1, "application/pdf")}
    data = {
        "company_name": "Premier Energies Limited",
        "cin": "U40106TG1995PLC019749",
        "filing_type": "RHP",
        "title": "Red Herring Prospectus",
        "source_url": "https://sebi.gov.in/premier-rhp.pdf",
    }
    # First upload
    res1 = await async_client.post("/v1/filings", files=files1, data=data)
    assert res1.status_code == 200
    ver1 = res1.json()["data"]["version_id"]
    storage_ref1 = res1.json()["data"]["storage_ref"]

    # Second upload with identical bytes and document
    files2 = {"file": ("test.pdf", TINY_PDF_BYTES_1, "application/pdf")}
    res2 = await async_client.post("/v1/filings", files=files2, data=data)
    assert res2.status_code == 200
    res2_json = res2.json()
    assert res2_json["status"] == "ok"
    ver2 = res2_json["data"]["version_id"]
    storage_ref2 = res2_json["data"]["storage_ref"]

    # Identical version returned
    assert ver1 == ver2
    assert storage_ref1 == storage_ref2
    # Warning populated
    assert any(w["code"] == "duplicate_upload" for w in res2_json["warnings"])

    # Verify database has exactly 1 version row
    stmt = select(DocumentVersion)
    db_versions = (await test_db_session.execute(stmt)).scalars().all()
    assert len(db_versions) == 1


@pytest.mark.asyncio
async def test_non_pdf_rejection(async_client: AsyncClient) -> None:
    """Acceptance Check B3: Non-PDF files are rejected with a typed error envelope."""
    non_pdf = b"Plain text file that is definitely not a PDF document."
    files = {"file": ("fake.pdf", non_pdf, "application/pdf")}
    data = {
        "company_name": "Vikram Solar",
        "filing_type": "RHP",
        "title": "RHP",
        "source_url": "https://sebi.gov.in/vikram.pdf",
    }
    response = await async_client.post("/v1/filings", files=files, data=data)

    assert response.status_code == 422
    res_json = response.json()
    assert res_json["status"] == "error"
    assert res_json["data"]["error_code"] == "INVALID_PDF_FORMAT"


@pytest.mark.asyncio
async def test_empty_file_rejection(async_client: AsyncClient) -> None:
    """Acceptance Check B3: Empty files are rejected with a typed error envelope."""
    empty_bytes = b""
    files = {"file": ("empty.pdf", empty_bytes, "application/pdf")}
    data = {
        "company_name": "Vikram Solar",
        "filing_type": "RHP",
        "title": "RHP",
        "source_url": "https://sebi.gov.in/vikram.pdf",
    }
    response = await async_client.post("/v1/filings", files=files, data=data)

    assert response.status_code == 422
    res_json = response.json()
    assert res_json["status"] == "error"
    assert res_json["data"]["error_code"] == "EMPTY_FILE_REJECTED"


@pytest.mark.asyncio
async def test_supersedes_chain(async_client: AsyncClient) -> None:
    """Acceptance Check B2: A corrigendum/addendum links to parent and chain
    endpoint lists them in order.
    """
    # 1. DRHP (Base)
    files_drhp = {"file": ("sael_drhp.pdf", TINY_PDF_BYTES_1, "application/pdf")}
    data_drhp = {
        "company_name": "SAEL Industries Limited",
        "cin": "U40100DL2008PLC183610",
        "filing_type": "DRHP",
        "title": "Draft Red Herring Prospectus",
        "source_url": "https://sebi.gov.in/sael-drhp.pdf",
        "version_label": "DRHP",
    }
    r1 = await async_client.post("/v1/filings", files=files_drhp, data=data_drhp)
    drhp_ver_id = r1.json()["data"]["version_id"]

    # 2. Corrigendum (supersedes DRHP)
    files_corr = {"file": ("sael_corrigendum.pdf", TINY_PDF_BYTES_2, "application/pdf")}
    data_corr = {
        "company_name": "SAEL Industries Limited",
        "cin": "U40100DL2008PLC183610",
        "filing_type": "CORRIGENDUM",
        "title": "Corrigendum to DRHP",
        "source_url": "https://sebi.gov.in/sael-corrigendum.pdf",
        "version_label": "Corrigendum-1",
        "supersedes_version_id": drhp_ver_id,
    }
    r2 = await async_client.post("/v1/filings", files=files_corr, data=data_corr)
    corr_ver_id = r2.json()["data"]["version_id"]

    # 3. Addendum (supersedes Corrigendum)
    files_add = {"file": ("sael_addendum.pdf", TINY_PDF_BYTES_3, "application/pdf")}
    data_add = {
        "company_name": "SAEL Industries Limited",
        "cin": "U40100DL2008PLC183610",
        "filing_type": "ADDENDUM",
        "title": "Addendum to DRHP",
        "source_url": "https://sebi.gov.in/sael-addendum.pdf",
        "version_label": "Addendum-1",
        "supersedes_version_id": corr_ver_id,
    }
    r3 = await async_client.post("/v1/filings", files=files_add, data=data_add)
    add_ver_id = r3.json()["data"]["version_id"]

    # Query GET /v1/filings/{add_ver_id}
    chain_res = await async_client.get(f"/v1/filings/{add_ver_id}")
    assert chain_res.status_code == 200
    chain_data = chain_res.json()["data"]

    assert chain_data["version"]["version_id"] == add_ver_id
    chain = chain_data["chain"]
    assert len(chain) == 3
    # Ordered oldest to newest: DRHP -> Corrigendum -> Addendum
    assert chain[0]["version_id"] == drhp_ver_id
    assert chain[1]["version_id"] == corr_ver_id
    assert chain[2]["version_id"] == add_ver_id


@pytest.mark.asyncio
async def test_storage_hash_immutability(async_client: AsyncClient) -> None:
    """Acceptance Check B4: Stored bytes' sha256 equals recorded sha256."""
    files = {"file": ("waaree.pdf", TINY_PDF_BYTES_1, "application/pdf")}
    data = {
        "company_name": "Waaree Energies",
        "filing_type": "DRHP",
        "title": "DRHP",
        "source_url": "https://sebi.gov.in/waaree.pdf",
    }
    res = await async_client.post("/v1/filings", files=files, data=data)
    assert res.status_code == 200
    version_info = res.json()["data"]
    storage_ref = version_info["storage_ref"]
    expected_sha256 = version_info["sha256"]

    # Read back bytes from storage service
    storage_svc = get_storage_service()
    stored_bytes = await storage_svc.get(storage_ref)
    assert hashlib.sha256(stored_bytes).hexdigest() == expected_sha256
    assert stored_bytes == TINY_PDF_BYTES_1


@pytest.mark.asyncio
async def test_company_matching_by_cin_vs_name(
    async_client: AsyncClient, test_db_session: AsyncSession
) -> None:
    """Matches company by CIN across multiple uploads with slight name variation."""
    files1 = {"file": ("doc1.pdf", TINY_PDF_BYTES_1, "application/pdf")}
    data1 = {
        "company_name": "Waaree Energies Ltd",
        "cin": "U29299MH1990PLC059468",
        "filing_type": "DRHP",
        "title": "DRHP",
        "source_url": "https://sebi.gov.in/1.pdf",
    }
    await async_client.post("/v1/filings", files=files1, data=data1)

    files2 = {"file": ("doc2.pdf", TINY_PDF_BYTES_2, "application/pdf")}
    data2 = {
        "company_name": "Waaree Energies Limited (HQ)",  # Variant name
        "cin": "U29299MH1990PLC059468",  # Same CIN
        "filing_type": "RHP",
        "title": "RHP",
        "source_url": "https://sebi.gov.in/2.pdf",
    }
    await async_client.post("/v1/filings", files=files2, data=data2)

    # Verify only 1 Company record exists
    companies = (await test_db_session.execute(select(Company))).scalars().all()
    assert len(companies) == 1
    assert companies[0].cin == "U29299MH1990PLC059468"
