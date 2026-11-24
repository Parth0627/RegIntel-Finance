# RegIntel Finance: Glossary Citation Audit & TODO Report (M3.1)

- **Date**: November 2026
- **Status**: Audit Report for M3.1 Curated Glossary Review Gate
- **Total Terms Curated**: 40
- **Terms with Verified Statutory or Filing Sources**: 30 (75.0%)
- **Terms Lacking Specific Evidence (Marked `source_refs: []`)**: 10 (25.0%)

---

## 1. Overview & Policy

Per the **M3.1 Curated Glossary Specification**:
> *"Do not invent citations; if no source exists, mark `source_refs` empty and flag it in a TODO report. The filing's own definition is preferred."*

To protect platform integrity as the trust anchor of Module 3, citations are never fabricated. When a statutory definition (e.g. Companies Act 2013, SEBI ICDR Regulations 2018, or Ind AS Accounting Standards) or an exact offer document page quotation was not verified, `source_refs` was left strictly empty (`[]`).

---

## 2. Terms Requiring Filing or Statutory Source Citations (10 Terms)

| Term ID | Canonical Name | Category | Difficulty | Linked Formula | Recommended Authoritative Source Needed |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`operating-profit`** | Operating Profit (EBIT) | `profitability` | `intermediate` | None | Guidance Note on Division II Ind AS Statement of Profit and Loss (ICAI) or Offer Document Section on Financial Indebtedness / EBITDA Reconciliation. |
| **`roce`** | Return on Capital Employed (ROCE) | `profitability` | `intermediate` | `formula_roce_v1` | Key Performance Indicators (KPI) table in DRHP/RHP Section "Basis for Issue Price". |
| **`book-value`** | Book Value Per Share (BVPS) | `balance-sheet` | `intermediate` | `formula_book_value_per_share_v1` | SEBI ICDR Schedule VI - "Basis for Issue Price - Net Asset Value per Equity Share". |
| **`current-ratio`** | Current Ratio | `balance-sheet` | `beginner` | `formula_current_ratio_v1` | Restated Consolidated Financial Information - Accounting Ratios footnote. |
| **`interest-coverage`** | Interest Coverage Ratio | `balance-sheet` | `intermediate` | `formula_interest_coverage_v1` | Companies Act Schedule III / Offer Document Key Ratios. |
| **`face-value`** | Face Value (Nominal Value) | `IPO` | `beginner` | None | Memorandum of Association (Capital Clause) / Offer Document Section "The Offer". |
| **`pe-ratio`** | Price-to-Earnings Ratio (P/E) | `risk` | `beginner` | `formula_pe_trailing_v1` | Basis for Issue Price - Comparison with Listed Industry Peers (P/E comparison table). |
| **`pb-ratio`** | Price-to-Book Ratio (P/B) | `risk` | `beginner` | `formula_pb_v1` | Listed Industry Peers Valuation Table (SEBI ICDR Schedule VI). |
| **`ev-to-ebitda`** | Enterprise Value to EBITDA | `risk` | `advanced` | `formula_ev_ebitda_v1` | Industry Research Report (CRISIL/Fitch/Care Edge) incorporated into Section "Industry Overview". |
| **`cagr`** | Compound Annual Growth Rate | `profitability` | `intermediate` | `formula_cagr_3y_v1` | General Definition / DRHP Section "Summary of Business". |

---

## 3. Review Gate Instructions for Human Reviewer

1. Each term in `data/glossary/terms.yaml` is currently set to `status: "DRAFT"`.
2. When reviewing each term:
   - Verify that definitions adhere to plain-language, non-advisory educational standards.
   - Verify that worked examples reflect Indian capital markets context (e.g. Waaree, Premier, Vikram Solar).
   - Once verified, update `status: "APPROVED"` and set `reviewed_by: "<reviewer_id>"`.
3. Only terms marked `APPROVED` will be served to learners via public endpoints (`GET /v1/glossary`).
