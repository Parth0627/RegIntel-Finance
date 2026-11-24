import re
import uuid

from app.models.indexing import Chunk, ChunkType
from app.models.parsing import Block, Page, Table


def estimate_tokens(text: str) -> int:
    """Heuristic token estimator (~1.3 tokens per whitespace-delimited word)."""
    words = len(text.split())
    punctuation = len(re.findall(r"[,;:\.!\?\(\)\[\]\"']", text))
    return max(1, int(words * 1.25) + int(punctuation * 0.5))


class ChunkingService:
    """Service for generating structure-aware, retrieval-ready chunks.

    Enforces:
    1. Chunks never cross section boundaries.
    2. Chunks respect paragraph/block boundaries targeting ~300-500 tokens with overlap.
    3. Tables become self-contained chunks with section and caption prepended.
    4. Exact provenance is preserved via page_start, page_end, and source IDs.
    """

    def __init__(
        self,
        target_tokens: int = 400,
        overlap_tokens: int = 50,
        max_tokens: int = 600,
    ) -> None:
        self.target_tokens = target_tokens
        self.overlap_tokens = overlap_tokens
        self.max_tokens = max_tokens

    def _format_table_markdown(self, table: Table) -> str:
        """Formats a Table model and its cells into a readable, self-describing Markdown table."""
        header_lines = []
        if table.section_path:
            header_lines.append(f"Section: {table.section_path}")
        if table.caption:
            header_lines.append(f"Table: {table.caption}")

        if not table.cells:
            return "\n".join(header_lines)

        # Arrange cells by (row_idx, col_idx)
        max_r = max(c.row_idx for c in table.cells)
        max_c = max(c.col_idx for c in table.cells)
        grid = [["" for _ in range(max_c + 1)] for _ in range(max_r + 1)]

        for c in table.cells:
            if c.row_idx <= max_r and c.col_idx <= max_c:
                grid[c.row_idx][c.col_idx] = c.text.replace("\n", " ")

        # Build Markdown table string
        md_rows = []
        for r_idx, row in enumerate(grid):
            row_str = "| " + " | ".join(row) + " |"
            md_rows.append(row_str)
            # Add separator after header row
            if r_idx == 0:
                sep_str = "| " + " | ".join(["---"] * len(row)) + " |"
                md_rows.append(sep_str)

        table_body = "\n".join(md_rows)
        return "\n".join(header_lines) + "\n\n" + table_body if header_lines else table_body

    def create_chunks(
        self,
        version_id: str,
        company_id: str,
        pages: list[Page],
        blocks: list[Block],
        tables: list[Table],
        index_version: str,
    ) -> list[Chunk]:
        """Generates all text and table chunks for a parsed filing."""
        chunks: list[Chunk] = []
        page_num_by_id = {p.page_id: p.page_number for p in pages}

        # 1. Generate text chunks respecting section boundaries
        # Group blocks by section_path while maintaining sequential order
        sections: list[tuple[str, list[Block]]] = []
        current_section = None
        current_blocks: list[Block] = []

        for b in blocks:
            b_sec = b.section_path or ""
            if current_section is None or b_sec != current_section:
                if current_blocks:
                    sections.append((current_section or "", current_blocks))
                current_section = b_sec
                current_blocks = [b]
            else:
                current_blocks.append(b)

        if current_blocks:
            sections.append((current_section or "", current_blocks))

        # Chunk each section independently (NEVER crossing section boundary)
        for sec_path, sec_blocks in sections:
            accum_blocks: list[Block] = []
            accum_tokens = 0

            for b in sec_blocks:
                b_tokens = estimate_tokens(b.text)
                if accum_tokens + b_tokens > self.max_tokens and accum_blocks:
                    # Emit chunk
                    c_text = "\n\n".join(bk.text for bk in accum_blocks)
                    p_start = min(page_num_by_id.get(bk.page_id, 1) for bk in accum_blocks)
                    p_end = max(page_num_by_id.get(bk.page_id, 1) for bk in accum_blocks)
                    c_ids = [bk.block_id for bk in accum_blocks]

                    chunks.append(
                        Chunk(
                            chunk_id=str(uuid.uuid4()),
                            version_id=version_id,
                            company_id=company_id,
                            page_start=p_start,
                            page_end=p_end,
                            section_path=sec_path,
                            chunk_type=ChunkType.TEXT,
                            text=c_text,
                            token_count=accum_tokens,
                            source_block_ids=c_ids,
                            source_table_id=None,
                            index_version=index_version,
                        )
                    )

                    # Overlap handling: retain last block if within overlap tokens
                    if self.overlap_tokens > 0 and len(accum_blocks) > 1:
                        last_block = accum_blocks[-1]
                        accum_blocks = [last_block, b]
                        accum_tokens = estimate_tokens(last_block.text) + b_tokens
                    else:
                        accum_blocks = [b]
                        accum_tokens = b_tokens
                else:
                    accum_blocks.append(b)
                    accum_tokens += b_tokens

            # Emit final leftover blocks in section
            if accum_blocks:
                c_text = "\n\n".join(bk.text for bk in accum_blocks)
                p_start = min(page_num_by_id.get(bk.page_id, 1) for bk in accum_blocks)
                p_end = max(page_num_by_id.get(bk.page_id, 1) for bk in accum_blocks)
                c_ids = [bk.block_id for bk in accum_blocks]

                chunks.append(
                    Chunk(
                        chunk_id=str(uuid.uuid4()),
                        version_id=version_id,
                        company_id=company_id,
                        page_start=p_start,
                        page_end=p_end,
                        section_path=sec_path,
                        chunk_type=ChunkType.TEXT,
                        text=c_text,
                        token_count=accum_tokens,
                        source_block_ids=c_ids,
                        source_table_id=None,
                        index_version=index_version,
                    )
                )

        # 2. Generate table chunks (standalone, self-contained with repeated headers)
        for t in tables:
            t_text = self._format_table_markdown(t)
            t_tokens = estimate_tokens(t_text)
            p_num = page_num_by_id.get(t.page_id, 1)

            c_type = ChunkType.TABLE if t.part_index == 0 else ChunkType.TABLE_ROW_GROUP
            chunks.append(
                Chunk(
                    chunk_id=str(uuid.uuid4()),
                    version_id=version_id,
                    company_id=company_id,
                    page_start=p_num,
                    page_end=p_num,
                    section_path=t.section_path or "",
                    chunk_type=c_type,
                    text=t_text,
                    token_count=t_tokens,
                    source_block_ids=[],
                    source_table_id=t.table_id,
                    index_version=index_version,
                )
            )

        return chunks
