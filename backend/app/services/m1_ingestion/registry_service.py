import hashlib

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import NotFoundError, ValidationError
from app.models.filings import Document, DocumentVersion, FilingType
from app.repositories.filings_repository import FilingsRepository
from app.schemas.filings import DocumentVersionSummary, FilingChainResponse
from app.services.m1_ingestion.storage import StorageService, get_storage_service


class RegistryService:
    """Service orchestrating company resolution, document management,
    and immutable version storage.
    """

    def __init__(
        self,
        session: AsyncSession,
        storage_service: StorageService | None = None,
    ) -> None:
        self.session = session
        self.repo = FilingsRepository(session)
        self.storage = storage_service or get_storage_service()

    @staticmethod
    def validate_pdf_bytes(content: bytes) -> None:
        """Validates that bytes are non-empty and start with the standard PDF magic header."""
        if not content or len(content) == 0:
            raise ValidationError("Uploaded file is empty (0 bytes)", code="EMPTY_FILE_REJECTED")

        # Strip optional leading whitespace or UTF-8 BOM
        stripped = content.lstrip(b"\xef\xbb\xbf \t\r\n")
        if not stripped.startswith(b"%PDF-"):
            raise ValidationError(
                "Uploaded file is not a valid PDF document (missing %PDF- magic bytes)",
                code="INVALID_PDF_FORMAT",
            )

    @staticmethod
    def compute_sha256(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest().lower()

    @staticmethod
    def to_summary(version: DocumentVersion) -> DocumentVersionSummary:
        doc = version.document
        company = doc.company
        return DocumentVersionSummary(
            version_id=version.version_id,
            document_id=version.document_id,
            company_id=company.company_id,
            company_name=company.canonical_name,
            cin=company.cin,
            filing_type=doc.filing_type.value,
            title=doc.title,
            source_url=doc.source_url,
            version_label=version.version_label,
            sha256=version.sha256,
            storage_ref=version.storage_ref,
            byte_size=version.byte_size,
            page_count=version.page_count,
            status=version.status,
            supersedes_version_id=version.supersedes_version_id,
            ingested_at=version.ingested_at,
        )

    async def register_filing_bytes(
        self,
        content: bytes,
        company_name: str,
        filing_type: FilingType,
        title: str,
        source_url: str,
        cin: str | None = None,
        isin: str | None = None,
        sector: str = "Renewable Energy",
        supersedes_version_id: str | None = None,
        version_label: str = "v1",
    ) -> tuple[DocumentVersionSummary, bool]:
        """Registers a filing from raw bytes. Returns (summary, is_duplicate)."""
        # 1. Validate PDF format
        self.validate_pdf_bytes(content)
        sha256_hash = self.compute_sha256(content)
        byte_size = len(content)

        # 2. Company Resolution (match on CIN first, then normalized name)
        company = None
        if cin and cin.strip():
            company = await self.repo.get_company_by_cin(cin.strip())
        if not company:
            company = await self.repo.get_company_by_name(company_name.strip())
        if not company:
            company = await self.repo.create_company(
                canonical_name=company_name,
                cin=cin,
                isin=isin,
                sector=sector,
            )

        # 3. The same file already stored for this company (under any document title) is a duplicate
        same_file = await self.session.execute(
            select(DocumentVersion)
            .options(selectinload(DocumentVersion.document).selectinload(Document.company))
            .join(Document, Document.document_id == DocumentVersion.document_id)
            .where(Document.company_id == company.company_id, DocumentVersion.sha256 == sha256_hash)
            .limit(1)
        )
        existing_for_company = same_file.scalar_one_or_none()
        if existing_for_company:
            return self.to_summary(existing_for_company), True

        # 4. Document Resolution
        document = await self.repo.get_document(
            company_id=company.company_id,
            filing_type=filing_type,
            title=title,
        )
        if not document:
            document = await self.repo.create_document(
                company_id=company.company_id,
                filing_type=filing_type,
                title=title,
                source_url=source_url,
            )

        # 4. Check for existing version (Idempotency check)
        existing_version = await self.repo.get_version_by_document_and_hash(
            document_id=document.document_id,
            sha256=sha256_hash,
        )
        if existing_version:
            return self.to_summary(existing_version), True

        # 5. Validate supersedes_version_id if supplied
        if supersedes_version_id:
            parent = await self.repo.get_version_by_id(supersedes_version_id)
            if not parent:
                raise ValidationError(
                    f"Referenced supersedes_version_id not found: {supersedes_version_id}",
                    code="SUPERSEDES_VERSION_NOT_FOUND",
                )

        # 6. Store immutable bytes content-addressed
        storage_ref = await self.storage.store(content, sha256_hash)

        # 7. Persist document_version in DB
        version = await self.repo.create_version(
            document_id=document.document_id,
            sha256=sha256_hash,
            version_label=version_label,
            storage_ref=storage_ref,
            byte_size=byte_size,
            supersedes_version_id=supersedes_version_id,
        )
        await self.session.commit()

        return self.to_summary(version), False

    async def get_filing_chain(self, version_id: str) -> FilingChainResponse:
        """Retrieves version metadata and its complete supersedes chain."""
        version = await self.repo.get_version_by_id(version_id)
        if not version:
            raise NotFoundError(
                f"Document version not found: {version_id}",
                code="VERSION_NOT_FOUND",
            )

        chain = await self.repo.get_supersedes_chain(version_id)
        return FilingChainResponse(
            version=self.to_summary(version),
            chain=[self.to_summary(v) for v in chain],
        )
