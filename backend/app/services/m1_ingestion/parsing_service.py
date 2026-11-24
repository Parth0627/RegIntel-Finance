import logging
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pdfplumber
from PIL import Image

from app.core.config import get_settings
from app.models.parsing import Block, BlockType, Page, Table, TableCell

logger = logging.getLogger("regintel.parsing")


@dataclass
class ParsedCell:
    row_idx: int
    col_idx: int
    rowspan: int = 1
    colspan: int = 1
    text: str = ""
    is_header: bool = False
    bbox: list[float] | None = None


@dataclass
class ParsedTable:
    caption: str | None
    bbox: list[float]
    header_rows: int
    section_path: str
    cells: list[ParsedCell] = field(default_factory=list)


@dataclass
class ParsedBlock:
    block_type: BlockType
    reading_order: int
    text: str
    bbox: list[float]
    section_path: str


@dataclass
class ParsedPage:
    page_number: int  # 1-based
    width: float
    height: float
    ocr_used: bool
    ocr_confidence: float | None
    text_quality_flag: str | None
    blocks: list[ParsedBlock] = field(default_factory=list)
    tables: list[ParsedTable] = field(default_factory=list)


class ParsingService:
    """Service for parsing regulatory filing PDFs into structured pages, blocks, and tables.

    Preserves 1-based page numbers (PDF.js consistent), exact bounding boxes [x0, y0, x1, y1],
    tracks section hierarchies from headings, falls back to OCR for low-quality pages, and
    splits multi-row tables repeating header rows.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self._ocr_engine = None

    def _get_ocr_engine(self) -> Any:
        """Lazily initialize OCR engine (rapidocr)."""
        if self._ocr_engine is None:
            try:
                from rapidocr import RapidOCR

                self._ocr_engine = RapidOCR()
                logger.info("Initialized RapidOCR engine for fallback OCR")
            except Exception as e:
                logger.warning(f"Could not initialize RapidOCR: {e}")
                self._ocr_engine = False
        return self._ocr_engine

    def _run_ocr_on_image(self, img: Image.Image) -> tuple[str, float]:
        """Run OCR on a PIL Image and return (text, confidence 0-100)."""
        # 1. Try pytesseract if configured
        if self.settings.TESSERACT_CMD:
            try:
                import pytesseract

                pytesseract.pytesseract.tesseract_cmd = self.settings.TESSERACT_CMD
                data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
                confs = [
                    float(c)
                    for c in data.get("conf", [])
                    if str(c).replace(".", "", 1).isdigit() and float(c) > 0
                ]
                text = " ".join([w for w in data.get("text", []) if w.strip()])
                avg_conf = sum(confs) / len(confs) if confs else 50.0
                return text, avg_conf
            except Exception as e:
                logger.warning(f"Pytesseract failed, falling back to RapidOCR: {e}")

        # 2. Try RapidOCR
        engine = self._get_ocr_engine()
        if engine and engine is not False:
            try:
                import numpy as np

                img_np = np.array(img)
                out = engine(img_np)
                if out:
                    txts = getattr(out, "txts", None)
                    scores = getattr(out, "scores", None)
                    if txts:
                        text = " ".join(txts)
                        avg_score = (sum(scores) / len(scores) * 100.0) if scores else 60.0
                        return text, float(avg_score)
            except Exception as e:
                logger.warning(f"RapidOCR extraction failed: {e}")

        # Fallback default
        return "", 30.0

    def _classify_block_text(
        self,
        text: str,
        font_size: float = 10.0,
        avg_page_size: float = 10.0,
    ) -> BlockType:
        """Classify a text block into heading, paragraph, list_item, caption, or footnote."""
        cleaned = text.strip()
        if not cleaned:
            return BlockType.OTHER

        # Footnote check
        is_fn = cleaned.startswith(("*", "†", "‡", "§")) or bool(
            re.match(r"^\(?\d+\)?\s+(Source|Note|Includes|Figures):", cleaned, re.I)
        )
        if is_fn:
            return BlockType.FOOTNOTE

        # Table caption check
        is_caption = bool(
            re.match(r"^(Table|Schedule|Annexure|Exhibit|Statement)\s+\d+[:.]", cleaned, re.I)
            or re.match(r"^Table\s+of\s+Contents", cleaned, re.I)
        )
        if is_caption:
            return BlockType.TABLE_CAPTION

        # List item check
        if re.match(r"^(\([a-z0-9]+\)|[•\-\–\—]|\d+\.|\([ivxlcdm]+\))\s+", cleaned, re.I):
            return BlockType.LIST_ITEM

        # Heading detection based on font size or structural naming
        is_large_font = font_size >= (avg_page_size * 1.25)
        is_heading_pattern = bool(
            re.match(r"^(SECTION|PART|ITEM|CHAPTER)\s+[IVX0-9]+[:\.\s]", cleaned, re.I)
            or re.match(r"^\d+(\.\d+)*\s+[A-Z]", cleaned)
            or (cleaned.isupper() and len(cleaned.split()) <= 12 and len(cleaned) > 3)
            or (len(cleaned.split()) <= 8 and cleaned.istitle() and is_large_font)
        )

        if is_large_font or is_heading_pattern:
            return BlockType.HEADING

        return BlockType.PARAGRAPH

    def parse_document(
        self,
        pdf_path: str | Path,
        version_id: str,
    ) -> tuple[list[Page], list[Block], list[Table], list[TableCell]]:
        """Parse an entire PDF into SQLAlchemy model entities.

        Args:
            pdf_path: Absolute or relative path to PDF file.
            version_id: UUID string of the parent DocumentVersion.

        Returns:
            Tuple of (pages, blocks, tables, table_cells) ready for database insertion.
        """
        path = Path(pdf_path)
        if not path.is_file():
            raise FileNotFoundError(f"PDF file does not exist at {path}")

        parsed_pages: list[Page] = []
        parsed_blocks: list[Block] = []
        parsed_tables: list[Table] = []
        parsed_cells: list[TableCell] = []

        heading_stack: list[str] = []

        with pdfplumber.open(path) as pdf:
            total_pages = len(pdf.pages)
            logger.info(f"Starting parsing for version {version_id} ({total_pages} pages)")

            for page_idx, pl_page in enumerate(pdf.pages):
                page_number = page_idx + 1  # 1-based (aligns with PDF.js)
                width = float(pl_page.width)
                height = float(pl_page.height)

                page_id = str(uuid.uuid4())

                # 1. Native text extraction and quality check
                raw_text = pl_page.extract_text() or ""
                words = pl_page.extract_words() or []

                ocr_used = False
                ocr_confidence: float | None = None
                text_quality_flag: str | None = None

                # Detect if page text layer is missing or degraded
                clean_char_count = len(re.sub(r"\s+", "", raw_text))
                if clean_char_count < 30:
                    ocr_used = True
                    try:
                        page_img = pl_page.to_image(resolution=150).original
                        ocr_text, conf = self._run_ocr_on_image(page_img)
                        ocr_confidence = round(conf, 2)
                        if ocr_confidence < self.settings.OCR_CONFIDENCE_THRESHOLD:
                            text_quality_flag = "LOW_OCR"
                        raw_text = ocr_text or raw_text
                    except Exception as ocr_err:
                        logger.warning(f"OCR failed for page {page_number}: {ocr_err}")
                        ocr_confidence = 20.0
                        text_quality_flag = "LOW_OCR"

                # Create Page record
                page_record = Page(
                    page_id=page_id,
                    version_id=version_id,
                    page_number=page_number,
                    width=round(width, 2),
                    height=round(height, 2),
                    ocr_used=ocr_used,
                    ocr_confidence=ocr_confidence,
                    text_quality_flag=text_quality_flag,
                )
                parsed_pages.append(page_record)

                # 2. Extract and format tables
                pl_tables = pl_page.find_tables() or []
                table_bboxes: list[list[float]] = []

                for table_idx, t in enumerate(pl_tables):
                    t_bbox = [round(float(c), 2) for c in t.bbox]
                    table_bboxes.append(t_bbox)

                    extracted_data = t.extract() or []
                    if not extracted_data:
                        continue

                    # Determine header rows (default 1)
                    header_rows = 1
                    total_rows = len(extracted_data)
                    data_rows_count = max(0, total_rows - header_rows)

                    current_section = " > ".join(heading_stack) if heading_stack else ""
                    base_caption = f"Table on page {page_number} (Item {table_idx + 1})"

                    max_rows = self.settings.MAX_TABLE_ROWS_PER_SPLIT
                    needs_split = data_rows_count > max_rows

                    # Build root table
                    root_table_id = str(uuid.uuid4())
                    root_table = Table(
                        table_id=root_table_id,
                        version_id=version_id,
                        page_id=page_id,
                        caption=base_caption,
                        bbox=t_bbox,
                        header_rows=header_rows,
                        section_path=current_section,
                        part_index=0,
                        parent_table_id=None,
                    )
                    parsed_tables.append(root_table)

                    # Build root table cells
                    for r_idx, row in enumerate(extracted_data):
                        for c_idx, cell_value in enumerate(row):
                            cell_text = str(cell_value or "").strip()
                            is_hdr = r_idx < header_rows
                            parsed_cells.append(
                                TableCell(
                                    cell_id=str(uuid.uuid4()),
                                    table_id=root_table_id,
                                    row_idx=r_idx,
                                    col_idx=c_idx,
                                    rowspan=1,
                                    colspan=1,
                                    text=cell_text,
                                    is_header=is_hdr,
                                    bbox=t_bbox,
                                )
                            )

                    # If large table, split into parts with repeated header rows
                    if needs_split:
                        header_data = extracted_data[:header_rows]
                        data_data = extracted_data[header_rows:]

                        part_num = 1
                        total_parts = (data_rows_count + max_rows - 1) // max_rows

                        for start_idx in range(0, data_rows_count, max_rows):
                            slice_rows = data_data[start_idx : start_idx + max_rows]
                            child_table_id = str(uuid.uuid4())
                            child_caption = f"{base_caption} [Part {part_num}/{total_parts}]"

                            child_table = Table(
                                table_id=child_table_id,
                                version_id=version_id,
                                page_id=page_id,
                                caption=child_caption,
                                bbox=t_bbox,
                                header_rows=header_rows,
                                section_path=current_section,
                                part_index=part_num,
                                parent_table_id=root_table_id,
                            )
                            parsed_tables.append(child_table)

                            # 1. Repeat headers in child part
                            for r_idx, row in enumerate(header_data):
                                for c_idx, cell_value in enumerate(row):
                                    parsed_cells.append(
                                        TableCell(
                                            cell_id=str(uuid.uuid4()),
                                            table_id=child_table_id,
                                            row_idx=r_idx,
                                            col_idx=c_idx,
                                            rowspan=1,
                                            colspan=1,
                                            text=str(cell_value or "").strip(),
                                            is_header=True,
                                            bbox=t_bbox,
                                        )
                                    )

                            # 2. Add slice data rows
                            for offset_idx, row in enumerate(slice_rows):
                                r_idx = header_rows + offset_idx
                                for c_idx, cell_value in enumerate(row):
                                    parsed_cells.append(
                                        TableCell(
                                            cell_id=str(uuid.uuid4()),
                                            table_id=child_table_id,
                                            row_idx=r_idx,
                                            col_idx=c_idx,
                                            rowspan=1,
                                            colspan=1,
                                            text=str(cell_value or "").strip(),
                                            is_header=False,
                                            bbox=t_bbox,
                                        )
                                    )

                            part_num += 1

                # 3. Extract text blocks and build section hierarchy
                font_sizes = [float(w.get("size", 10.0)) for w in words if "size" in w]
                avg_font_size = sum(font_sizes) / len(font_sizes) if font_sizes else 10.0

                # Group words outside of table bounding boxes into lines
                lines_by_top: dict[int, list[dict[str, Any]]] = {}
                for w in words:
                    wx0 = float(w["x0"])
                    wtop = float(w["top"])
                    wx1 = float(w["x1"])
                    wbot = float(w["bottom"])
                    in_table = any(
                        tb[0] <= wx0 and wx1 <= tb[2] and tb[1] <= wtop and wbot <= tb[3]
                        for tb in table_bboxes
                    )
                    if in_table:
                        continue

                    bucket = int(wtop // 6)
                    lines_by_top.setdefault(bucket, []).append(w)

                reading_order = 0
                sorted_buckets = sorted(lines_by_top.keys())

                for bucket in sorted_buckets:
                    line_words = sorted(lines_by_top[bucket], key=lambda x: float(x["x0"]))
                    line_text = " ".join([w["text"] for w in line_words if w.get("text")]).strip()
                    if not line_text:
                        continue

                    min_x0 = min(float(w["x0"]) for w in line_words)
                    min_top = min(float(w["top"]) for w in line_words)
                    max_x1 = max(float(w["x1"]) for w in line_words)
                    max_bottom = max(float(w["bottom"]) for w in line_words)
                    line_bbox = [
                        round(min_x0, 2),
                        round(min_top, 2),
                        round(max_x1, 2),
                        round(max_bottom, 2),
                    ]

                    line_font_size = max(float(w.get("size", 10.0)) for w in line_words)

                    # Classify block
                    block_type = self._classify_block_text(line_text, line_font_size, avg_font_size)

                    # Section detection
                    if block_type == BlockType.HEADING:
                        heading_clean = re.sub(r"^\d+(\.\d+)*\s*", "", line_text).strip()
                        if line_font_size >= (avg_font_size * 1.5) or line_text.isupper():
                            heading_stack = [heading_clean]
                        elif len(heading_stack) > 1:
                            heading_stack[-1] = heading_clean
                        else:
                            heading_stack.append(heading_clean)

                    current_section_path = " > ".join(heading_stack) if heading_stack else ""

                    block_record = Block(
                        block_id=str(uuid.uuid4()),
                        page_id=page_id,
                        block_type=block_type,
                        reading_order=reading_order,
                        text=line_text,
                        bbox=line_bbox,
                        section_path=current_section_path,
                    )
                    parsed_blocks.append(block_record)
                    reading_order += 1

                # If no text blocks were generated but text exists (e.g. OCR)
                if reading_order == 0 and raw_text.strip():
                    current_section_path = " > ".join(heading_stack) if heading_stack else ""
                    fallback_block = Block(
                        block_id=str(uuid.uuid4()),
                        page_id=page_id,
                        block_type=BlockType.PARAGRAPH,
                        reading_order=0,
                        text=raw_text.strip(),
                        bbox=[0.0, 0.0, round(width, 2), round(height, 2)],
                        section_path=current_section_path,
                    )
                    parsed_blocks.append(fallback_block)

            logger.info(
                f"Finished parsing version {version_id}: {len(parsed_pages)} pages, "
                f"{len(parsed_blocks)} blocks, {len(parsed_tables)} tables, "
                f"{len(parsed_cells)} cells."
            )

        return parsed_pages, parsed_blocks, parsed_tables, parsed_cells
