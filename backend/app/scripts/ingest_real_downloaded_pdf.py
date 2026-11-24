"""Automated Ingestion Pipeline for Real Downloaded SEBI Filing PDFs.

Scans data/imports/ (including company_intel subfolders) for downloaded official SEBI
prospectuses and annual reports, automatically identifies each company by filename
or first-page PDF text, copies them to raw storage, extracts real page citations,
and updates database evidence records, page counts, and graph citations.
"""

from collections.abc import Sequence
from datetime import UTC, datetime
import hashlib
import logging
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys

import pypdf

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("regintel.real_pdf_ingester")

IMPORT_DIRS = [
    Path("data/imports"),
    Path("data/imports/company_intel"),
    Path("data/imports/Company Intel"),
]
STORAGE_RAW_DIR = Path("data/storage/raw")
DB_PATH = Path("data/regintel.db")

COMPANY_MATCH_KEYWORDS = [
    ("aadhar", "U66010KA2010PLC053755", "Aadhar Housing Finance Limited"),
    ("waaree", "U29299MH1990PLC059468", "Waaree Energies Limited"),
    ("premier", "U40106TG1995PLC019749", "Premier Energies Limited"),
    ("hyundai", "U34101TN1996PLC035410", "Hyundai Motor India Limited"),
    ("bajaj", "U65910PN2008PLC132228", "Bajaj Housing Finance Limited"),
    ("swiggy", "U74110KA2014PLC096430", "Swiggy Limited"),
    ("ntpc", "U40100DL2022GOI396323", "NTPC Green Energy Limited"),
    ("vikram", "U18100WB2005PLC106557", "Vikram Solar Limited"),
    ("sael", "U40100DL2008PLC183610", "SAEL Industries Limited"),
    ("saatvik", "U40106HR2015PLC057390", "Saatvik Green Energy Limited"),
    ("emmvee", "U40106KA2007PTC042211", "Emmvee Photovoltaic Power Limited"),
    ("ola", "U74999KA2017PLC099619", "Ola Electric Mobility Limited"),
    ("ather", "U40108KA2013PLC071649", "Ather Energy Limited"),
    ("hdb", "U65993GJ2007PLC064553", "HDB Financial Services Limited"),
    ("tata capital", "U65990MH1991PLC060670", "Tata Capital Limited"),
    ("tata", "U65990MH1991PLC060670", "Tata Capital Limited"),
    ("lenskart", "U33160DL2008PLC178343", "Lenskart Solutions Limited"),
    ("billionbrains", "U67120KA2016PTC087938", "Billionbrains Garage Ventures Private Limited"),
    ("groww", "U67120KA2016PTC087938", "Billionbrains Garage Ventures Private Limited"),
    ("meesho", "U72900KA2015PLC082263", "Meesho Limited"),
    ("emcure", "U24231PN1981PLC024188", "Emcure Pharmaceuticals Limited"),
    ("sai life", "U73100TG1999PLC031023", "Sai Life Sciences Limited"),
]


def identify_company(pdf_path: Path) -> tuple[str, str] | None:
    """Identify company by filename or by reading the first 5 pages of the PDF."""
    fn_lower = pdf_path.name.lower()
    for kw, cin, cname in COMPANY_MATCH_KEYWORDS:
        if kw in fn_lower:
            return cin, cname

    # If filename is generic (e.g. RHP.pdf, 12345.pdf, etc.), read first few pages
    try:
        reader = pypdf.PdfReader(str(pdf_path))
        num_pages_to_check = min(len(reader.pages), 6)
        extracted_text = ""
        for i in range(num_pages_to_check):
            page_text = reader.pages[i].extract_text() or ""
            extracted_text += " " + page_text.lower()

        for kw, cin, cname in COMPANY_MATCH_KEYWORDS:
            # Check exact CIN first
            if cin.lower() in extracted_text:
                return cin, cname
            # Check keyword
            if kw in extracted_text:
                return cin, cname
    except Exception as e:
        logger.warning(f"Could not read header of {pdf_path.name}: {e}")

    return None


def scan_and_ingest_all_pdfs() -> list[str]:
    STORAGE_RAW_DIR.mkdir(parents=True, exist_ok=True)
    ingested_companies = []

    # Gather all PDF files across target import dirs
    candidate_files: list[Path] = []
    for d in IMPORT_DIRS:
        if d.exists():
            for p in d.rglob("*.pdf"):
                if p not in candidate_files:
                    candidate_files.append(p)

    logger.info(f"Discovered {len(candidate_files)} PDF candidates in data/imports...")
    if not candidate_files:
        return ingested_companies

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    for pdf_path in candidate_files:
        size_mb = pdf_path.stat().st_size / (1024 * 1024)
        match = identify_company(pdf_path)
        if not match:
            logger.info(f"Could not identify company for {pdf_path.name} ({size_mb:.2f} MB), skipping.")
            continue

        cin, comp_name = match
        target_storage_file = STORAGE_RAW_DIR / f"{cin}.pdf"
        logger.info(f"--> Matched '{pdf_path.name}' ({size_mb:.1f} MB) to {comp_name} ({cin})")

        # Copy to storage
        shutil.copy2(pdf_path, target_storage_file)
        logger.info(f"Copied to {target_storage_file}")

        try:
            reader = pypdf.PdfReader(str(target_storage_file))
            page_count = len(reader.pages)
            logger.info(f"Verified: {page_count} pages detected in filing.")

            found_subsidiary_page = None
            found_financial_page = None
            sample_sub_quote = None
            sample_fin_quote = None

            search_limit = min(page_count, 450)
            for p_idx in range(min(40, search_limit), search_limit):
                try:
                    txt = reader.pages[p_idx].extract_text() or ""
                    txt_lower = txt.lower()

                    if not found_subsidiary_page and "subsidiary" in txt_lower:
                        sentences = [s.strip() for s in txt.split(".") if "subsidiary" in s.lower() and len(s.strip()) > 20]
                        if sentences:
                            found_subsidiary_page = p_idx + 1
                            sample_sub_quote = sentences[0][:220].strip() + "."
                            logger.info(f"Located subsidiary disclosure on Page {found_subsidiary_page}")

                    if not found_financial_page and ("revenue from operations" in txt_lower or "balance sheet" in txt_lower):
                        sentences = [s.strip() for s in txt.split(".") if ("revenue" in s.lower() or "balance" in s.lower()) and len(s.strip()) > 20]
                        if sentences:
                            found_financial_page = p_idx + 1
                            sample_fin_quote = sentences[0][:220].strip() + "."
                            logger.info(f"Located financial disclosure on Page {found_financial_page}")

                    if found_subsidiary_page and found_financial_page:
                        break
                except Exception:
                    continue

            # Update Document Version in DB
            cur.execute("""
                UPDATE document_version
                SET byte_size = ?, page_count = ?
                WHERE storage_ref = ?
            """, (pdf_path.stat().st_size, page_count, f"raw/{cin}.pdf"))

            # Update Evidence pages if found
            if found_subsidiary_page:
                cur.execute("""
                    UPDATE evidence
                    SET page = ?, quote = COALESCE(?, quote)
                    WHERE version_id IN (
                        SELECT dv.version_id FROM document_version dv
                        WHERE dv.storage_ref = ?
                    )
                    AND (section_path LIKE '%Subsidiaries%' OR section_path LIKE '%Corporate Structure%')
                """, (found_subsidiary_page, sample_sub_quote, f"raw/{cin}.pdf"))

            if found_financial_page:
                cur.execute("""
                    UPDATE evidence
                    SET page = ?, quote = COALESCE(?, quote)
                    WHERE version_id IN (
                        SELECT dv.version_id FROM document_version dv
                        WHERE dv.storage_ref = ?
                    )
                    AND (section_path LIKE '%Financial%' OR section_path IS NULL)
                """, (found_financial_page, sample_fin_quote, f"raw/{cin}.pdf"))

            conn.commit()
            if comp_name not in ingested_companies:
                ingested_companies.append(comp_name)
            logger.info(f"Successfully integrated official regulatory filing for {comp_name} ({page_count} pages)!\n")

        except Exception as exc:
            logger.error(f"Error parsing PDF for {comp_name}: {exc}", exc_info=True)

    conn.close()
    return ingested_companies


if __name__ == "__main__":
    ingested = scan_and_ingest_all_pdfs()
    if ingested:
        print(f"\nSuccessfully ingested real filings for:\n" + "\n".join(f" - {c}" for c in ingested))
    else:
        print("\nNo matching PDFs found in data/imports/ yet.")
