import tempfile
from pathlib import Path

import pytest
import yaml

from app.scripts.seed_corpus import seed_manifest

TINY_PDF_BYTES = (
    b"%PDF-1.4\n1 0 obj\n<< /Title (Test) >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"
)


@pytest.mark.asyncio
async def test_seed_manifest_idempotency(
    test_db_session: object,
    temp_storage: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Acceptance Check B5: Seed script is idempotent when executed multiple times."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)

        # Create dummy PDF files in a mock data/raw directory
        raw_dir = tmp_path / "data" / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        pdf1 = raw_dir / "waaree_drhp_2024.pdf"
        pdf1.write_bytes(TINY_PDF_BYTES)

        # Write test manifest
        manifest_data = {
            "companies": [
                {
                    "name": "Waaree Energies Limited",
                    "cin": "U29299MH1990PLC059468",
                    "sector": "Solar",
                    "filings": [
                        {
                            "id": "waaree_drhp",
                            "title": "DRHP",
                            "type": "DRHP",
                            "source_url": "https://sebi.gov.in/waaree.pdf",
                            "file_path": "data/raw/waaree_drhp_2024.pdf",
                            "version_label": "v1",
                        },
                        {
                            "id": "missing_filing",
                            "title": "Missing Filing",
                            "type": "RHP",
                            "source_url": "https://sebi.gov.in/missing.pdf",
                            "file_path": "data/raw/missing_file.pdf",  # File doesn't exist
                        },
                    ],
                }
            ]
        }
        manifest_file = tmp_path / "data" / "corpus_manifest.yaml"
        manifest_file.write_text(yaml.dump(manifest_data), encoding="utf-8")

        # First run: registers available filing, skips missing file with warning
        res1 = await seed_manifest(str(manifest_file), session=test_db_session)
        assert "waaree_drhp" in res1
        assert "missing_filing" not in res1
        version_id_1 = res1["waaree_drhp"]

        # Second run: must be completely idempotent, returning same version_id
        res2 = await seed_manifest(str(manifest_file), session=test_db_session)
        assert "waaree_drhp" in res2
        version_id_2 = res2["waaree_drhp"]

        assert version_id_1 == version_id_2
