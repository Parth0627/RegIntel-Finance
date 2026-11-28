# RegIntel Finance - Stock Universe Constituent Data

## Provenance and Acquisition Notes
- **Acquisition Mode**: Manual download (Zero programmatic web scraping per NSE Terms of Service).
- **Source**: NSE Indices (https://www.niftyindices.com/reports/reports-data-and-resources)
- **Download Date**: November 2026
- **Update Frequency**: Semi-annually upon index reconstitution.

## Constituent Datasets
1. `ind_nifty500list.csv`: Nifty 500 Index constituents representing ~95% of free-float market capitalization.
2. `ind_niftysmallcap250list.csv`: Nifty Smallcap 250 Index constituents.
3. `ind_niftymicrocap250list.csv`: Nifty Microcap 250 Index constituents.
4. `regintel_filing_coverage.csv`: listed RegIntel filing companies not in the files above.
   - Symbols were checked against the NSE scrip list.
   - ISINs were copied from each company's FY2025-26 annual report.
   - The ISIN is left blank where it has not been verified yet (Ola Electric, Aadhar Housing, Lenskart, Emcure, Emmvee).
   - These rows get size bucket UNKNOWN, because no index membership is confirmed.

## Size Bucket Classification Logic (Proxy)
- **LARGE**: Top 100 constituents of Nifty 500 (Nifty 100).
- **MID**: Next 150 constituents of Nifty 500 (Nifty Midcap 150).
- **SMALL**: Remaining 250 constituents of Nifty 500 and Nifty Smallcap 250.
- **MICRO**: Nifty Microcap 250 constituents.
- **UNKNOWN**: Unindexed or newly registered instruments without confirmed index membership.

