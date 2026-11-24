from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.filings import Company, Document, DocumentVersion, FilingType


class FilingsRepository:
    """Repository handling SQL persistence for Company, Document, and DocumentVersion entities."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_company_by_cin(self, cin: str) -> Company | None:
        stmt = select(Company).where(Company.cin == cin)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_company_by_name(self, canonical_name: str) -> Company | None:
        stmt = select(Company).where(Company.canonical_name.ilike(canonical_name.strip()))
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def create_company(
        self,
        canonical_name: str,
        cin: str | None = None,
        isin: str | None = None,
        sector: str = "Renewable Energy",
    ) -> Company:
        company = Company(
            company_id=str(uuid4()),
            canonical_name=canonical_name.strip(),
            cin=cin.strip() if cin else None,
            isin=isin.strip() if isin else None,
            sector=sector,
        )
        self.session.add(company)
        await self.session.flush()
        return company

    async def get_document(
        self,
        company_id: str,
        filing_type: FilingType,
        title: str,
    ) -> Document | None:
        stmt = select(Document).where(
            Document.company_id == company_id,
            Document.filing_type == filing_type,
            Document.title == title.strip(),
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def create_document(
        self,
        company_id: str,
        filing_type: FilingType,
        title: str,
        source_url: str,
    ) -> Document:
        document = Document(
            document_id=str(uuid4()),
            company_id=company_id,
            filing_type=filing_type,
            title=title.strip(),
            source_url=source_url.strip(),
        )
        self.session.add(document)
        await self.session.flush()
        return document

    async def get_version_by_document_and_hash(
        self,
        document_id: str,
        sha256: str,
    ) -> DocumentVersion | None:
        stmt = (
            select(DocumentVersion)
            .where(
                DocumentVersion.document_id == document_id,
                DocumentVersion.sha256 == sha256.lower(),
            )
            .options(selectinload(DocumentVersion.document).selectinload(Document.company))
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_version_by_id(self, version_id: str) -> DocumentVersion | None:
        stmt = (
            select(DocumentVersion)
            .where(DocumentVersion.version_id == version_id)
            .options(selectinload(DocumentVersion.document).selectinload(Document.company))
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    get_version = get_version_by_id

    async def create_version(
        self,
        document_id: str,
        sha256: str,
        version_label: str,
        storage_ref: str,
        byte_size: int,
        supersedes_version_id: str | None = None,
        page_count: int | None = None,
    ) -> DocumentVersion:
        version = DocumentVersion(
            version_id=str(uuid4()),
            document_id=document_id,
            sha256=sha256.lower(),
            version_label=version_label,
            supersedes_version_id=supersedes_version_id,
            storage_ref=storage_ref,
            byte_size=byte_size,
            page_count=page_count,
        )
        self.session.add(version)
        await self.session.flush()
        # Eagerly load relationship
        return await self.get_version_by_id(version.version_id) or version

    async def get_supersedes_chain(self, target_version_id: str) -> list[DocumentVersion]:
        """Builds the complete supersedes lineage chain for a document version
        from oldest to newest.
        """
        current = await self.get_version_by_id(target_version_id)
        if not current:
            return []

        # 1. Walk backward to root version via supersedes_version_id
        ancestors: list[DocumentVersion] = []
        curr_ancestor = current
        seen: set[str] = {current.version_id}

        while curr_ancestor.supersedes_version_id:
            parent_id = curr_ancestor.supersedes_version_id
            if parent_id in seen:
                break  # Cycle guard
            seen.add(parent_id)
            parent = await self.get_version_by_id(parent_id)
            if not parent:
                break
            ancestors.append(parent)
            curr_ancestor = parent

        # Oldest first
        chain: list[DocumentVersion] = list(reversed(ancestors))
        chain.append(current)

        # 2. Walk forward to descendants (versions that point to current or latest)
        curr_descendant = current
        while True:
            stmt = (
                select(DocumentVersion)
                .where(DocumentVersion.supersedes_version_id == curr_descendant.version_id)
                .options(selectinload(DocumentVersion.document).selectinload(Document.company))
            )
            res = await self.session.execute(stmt)
            child = res.scalar_one_or_none()
            if not child or child.version_id in seen:
                break
            seen.add(child.version_id)
            chain.append(child)
            curr_descendant = child

        return chain
