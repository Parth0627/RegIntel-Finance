from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.filings import DocumentVersion, DocumentVersionStatus
from app.models.parsing import Block, Page, Table, TableCell


class ParsingRepository:
    """Repository handling database operations for Page, Block, Table, and TableCell entities."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save_parsed_document(
        self,
        version_id: str,
        pages: list[Page],
        blocks: list[Block],
        tables: list[Table],
        cells: list[TableCell],
    ) -> None:
        """Transactionally replace prior parsed entities for version_id and persist new ones."""
        # 1. Clean up existing tables and pages for version_id (cascades blocks, cells)
        await self.session.execute(delete(Table).where(Table.version_id == version_id))
        await self.session.execute(delete(Page).where(Page.version_id == version_id))
        await self.session.flush()

        # 2. Batch add all parsed entities
        self.session.add_all(pages)
        self.session.add_all(blocks)
        self.session.add_all(tables)
        self.session.add_all(cells)

        # 3. Update document_version status and page_count
        stmt = select(DocumentVersion).where(DocumentVersion.version_id == version_id)
        result = await self.session.execute(stmt)
        version = result.scalar_one_or_none()
        if version:
            version.page_count = len(pages)
            version.status = DocumentVersionStatus.PARSED

        await self.session.commit()

    async def mark_version_failed(self, version_id: str, error_message: str | None = None) -> None:
        """Set document_version status to FAILED and clear partial rows."""
        await self.session.execute(delete(Table).where(Table.version_id == version_id))
        await self.session.execute(delete(Page).where(Page.version_id == version_id))
        stmt = select(DocumentVersion).where(DocumentVersion.version_id == version_id)
        result = await self.session.execute(stmt)
        version = result.scalar_one_or_none()
        if version:
            version.status = DocumentVersionStatus.FAILED
        await self.session.commit()

    async def get_page_with_blocks(self, version_id: str, page_number: int) -> Page | None:
        """Fetch a specific page with all its blocks ordered by reading_order."""
        stmt = (
            select(Page)
            .options(selectinload(Page.blocks))
            .where(Page.version_id == version_id, Page.page_number == page_number)
        )
        result = await self.session.execute(stmt)
        page = result.scalar_one_or_none()
        if page and page.blocks:
            page.blocks.sort(key=lambda b: b.reading_order)
        return page

    async def get_table_with_cells(self, table_id: str) -> Table | None:
        """Fetch a specific table with all its cells ordered by coordinates."""
        stmt = select(Table).options(selectinload(Table.cells)).where(Table.table_id == table_id)
        result = await self.session.execute(stmt)
        table = result.scalar_one_or_none()
        if table and table.cells:
            table.cells.sort(key=lambda c: (c.row_idx, c.col_idx))
        return table

    async def get_version_pages(self, version_id: str) -> Sequence[Page]:
        """Fetch all pages for a document version ordered by page_number."""
        stmt = select(Page).where(Page.version_id == version_id).order_by(Page.page_number)
        result = await self.session.execute(stmt)
        return result.scalars().all()
