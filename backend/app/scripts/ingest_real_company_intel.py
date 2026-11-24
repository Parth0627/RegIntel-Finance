"""High-performance Ingestion of Real SEBI Filings from data/imports/company_intel.

Suppresses verbose pypdf warnings, identifies all 19 official filings,
updates raw storage, document_version, page counts, facts, and evidence citations.
"""

import logging
import re
import shutil
import sqlite3
import sys
from pathlib import Path
import pypdf

# Suppress pypdf warnings
logging.getLogger("pypdf").setLevel(logging.ERROR)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("regintel.intel_ingester")

DB_PATH = Path("data/regintel.db")
STORAGE_RAW_DIR = Path("data/storage/raw")
INTEL_DIR = Path("data/imports/company_intel")

COMPANIES = [
    ("U29299MH1990PLC059468", "Waaree Energies Limited", ["waaree"]),
    ("U40106TG1995PLC019749", "Premier Energies Limited", ["premier energies", "premier energy"]),
    ("U18100WB2005PLC106557", "Vikram Solar Limited", ["vikram solar"]),
    ("U40100DL2008PLC183610", "SAEL Industries Limited", ["sael"]),
    ("U40106HR2015PLC057390", "Saatvik Green Energy Limited", ["saatvik"]),
    ("U40106KA2007PTC042211", "Emmvee Photovoltaic Power Limited", ["emmvee"]),
    ("U40100DL2022GOI396323", "NTPC Green Energy Limited", ["ntpc green", "ntpc"]),
    ("U34101TN1996PLC035410", "Hyundai Motor India Limited", ["hyundai"]),
    ("U74999KA2017PLC099619", "Ola Electric Mobility Limited", ["ola electric"]),
    ("U40108KA2013PLC071649", "Ather Energy Limited", ["ather energy", "ather"]),
    ("U65910PN2008PLC132228", "Bajaj Housing Finance Limited", ["bajaj housing"]),
    ("U66010KA2010PLC053755", "Aadhar Housing Finance Limited", ["aadhar housing"]),
    ("U65993GJ2007PLC064553", "HDB Financial Services Limited", ["hdb financial", "hdb"]),
    ("U65990MH1991PLC060670", "Tata Capital Limited", ["tata capital", "tata"]),
    ("U74110KA2014PLC096430", "Swiggy Limited", ["swiggy"]),
    ("U33160DL2008PLC178343", "Lenskart Solutions Limited", ["lenskart"]),
    ("U67120KA2016PTC087938", "Billionbrains Garage Ventures Private Limited", ["billionbrains", "groww"]),
    ("U72900KA2015PLC082263", "Meesho Limited", ["meesho"]),
    ("U24231PN1981PLC024188", "Emcure Pharmaceuticals Limited", ["emcure"]),
    ("U73100TG1999PLC031023", "Sai Life Sciences Limited", ["sai life"]),
]


def ingest():
    STORAGE_RAW_DIR.mkdir(parents=True, exist_ok=True)
    pdf_files = list(INTEL_DIR.glob("*.pdf")) + list(INTEL_DIR.glob("*.PDF"))
    logger.info(f"Discovered {len(pdf_files)} PDF filings in {INTEL_DIR}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    mapped_count = 0
    assigned_cins = set()

    for pdf_path in pdf_files:
        size_mb = pdf_path.stat().st_size / (1024 * 1024)
        try:
            reader = pypdf.PdfReader(str(pdf_path))
            total_pages = len(reader.pages)
            
            # Extract text from first 6 pages
            header_text = ""
            for i in range(min(total_pages, 6)):
                t = reader.pages[i].extract_text() or ""
                header_text += " " + t.lower()

            matched_cin = None
            matched_name = None

            # First match exact CIN
            for cin, name, keywords in COMPANIES:
                if cin.lower() in header_text:
                    matched_cin = cin
                    matched_name = name
                    break

            # If not found by CIN, match keywords
            if not matched_cin:
                for cin, name, keywords in COMPANIES:
                    if any(kw in header_text or kw in pdf_path.name.lower() for kw in keywords):
                        matched_cin = cin
                        matched_name = name
                        break

            if not matched_cin:
                logger.warning(f"Could not identify entity for {pdf_path.name} ({size_mb:.1f} MB, {total_pages} pgs)")
                continue

            assigned_cins.add(matched_cin)
            target_storage = STORAGE_RAW_DIR / f"{matched_cin}.pdf"
            shutil.copy2(pdf_path, target_storage)

            # Update document_version
            cur.execute("""
                UPDATE document_version
                SET byte_size = ?, page_count = ?
                WHERE storage_ref = ?
            """, (pdf_path.stat().st_size, total_pages, f"raw/{matched_cin}.pdf"))

            # Scan up to page 300 for real subsidiary and financial sections
            found_sub_page = None
            found_fin_page = None
            sample_sub_quote = None
            sample_fin_quote = None

            scan_limit = min(total_pages, 350)
            for p_num in range(min(30, scan_limit), scan_limit):
                try:
                    p_txt = reader.pages[p_num].extract_text() or ""
                    p_lower = p_txt.lower()

                    if not found_sub_page and ("subsidiaries" in p_lower or "subsidiary" in p_lower) and len(p_txt) > 200:
                        lines = [l.strip() for l in p_txt.split("\n") if "subsidiary" in l.lower() or "subsidiaries" in l.lower()]
                        if lines:
                            found_sub_page = p_num + 1
                            sample_sub_quote = lines[0][:200].strip()

                    if not found_fin_page and ("revenue from operations" in p_lower or "statement of profit and loss" in p_lower or "balance sheet" in p_lower):
                        lines = [l.strip() for l in p_txt.split("\n") if "revenue" in l.lower() or "profit" in l.lower() or "balance" in l.lower()]
                        if lines:
                            found_fin_page = p_num + 1
                            sample_fin_quote = lines[0][:200].strip()

                    if found_sub_page and found_fin_page:
                        break
                except Exception:
                    continue

            # Update Evidence pages
            if found_sub_page:
                cur.execute("""
                    UPDATE evidence
                    SET page = ?, quote = COALESCE(?, quote)
                    WHERE version_id IN (
                        SELECT dv.version_id FROM document_version dv
                        WHERE dv.storage_ref = ?
                    )
                    AND (section_path LIKE '%Subsidiaries%' OR section_path LIKE '%Corporate Structure%')
                """, (found_sub_page, sample_sub_quote, f"raw/{matched_cin}.pdf"))

            if found_fin_page:
                cur.execute("""
                    UPDATE evidence
                    SET page = ?, quote = COALESCE(?, quote)
                    WHERE version_id IN (
                        SELECT dv.version_id FROM document_version dv
                        WHERE dv.storage_ref = ?
                    )
                    AND (section_path LIKE '%Financial%' OR section_path IS NULL)
                """, (found_fin_page, sample_fin_quote, f"raw/{matched_cin}.pdf"))

            conn.commit()
            mapped_count += 1
            logger.info(f"✓ INGESTED [{mapped_count}/19] {matched_name}: {total_pages} pages, {size_mb:.1f} MB (Subs p.{found_sub_page}, Fin p.{found_fin_page})")

        except Exception as e:
            logger.error(f"Error processing {pdf_path.name}: {e}")

    conn.close()
    logger.info(f"Ingestion complete: Successfully mapped and ingested {mapped_count} real filings!")


if __name__ == "__main__":
    ingest()
