# Pilot Entities & Unverified CIN Register (TODO)

This register tracks canonical entities and mentions from pilot filings where MCA CIN or ISIN is pending human verification.

## 1. Verified Pilot Issuers (Seeded)
The following 4 pilot issuers are verified from the SEBI regulatory filings manifest:

| Company Name | Entity Type | CIN | ISIN | Status |
|---|---|---|---|:---:|
| Waaree Energies Limited | COMPANY | `U29299MH1990PLC059468` | `INE739V01019` | `APPROVED` |
| Premier Energies Limited | COMPANY | `U40106TG1995PLC019749` | `INE248U01012` | `APPROVED` |
| Vikram Solar Limited | COMPANY | `U18100WB2005PLC106557` | `INE749R01016` | `APPROVED` |
| SAEL Industries Limited | COMPANY | `U40100DL2008PLC183610` | `INE003N01018` | `APPROVED` |

---

## 2. Pending Verification (To verify via MCA21 / BSE / NSE)
The following candidate mentions appear in pilot filings (subsidiaries, promoters, major suppliers) and require CIN lookup:

- [ ] **Waaree Solar Private Limited** (Subsidiary of Waaree Energies Limited) - CIN pending verification.
- [ ] **Waaree Renewable Technologies Limited** (Group / Sister company) - CIN `L93000MH1999PLC120470` (BSE: 534618) - verify exact MCA string.
- [ ] **Sangam Power Private Limited** - Pending CIN.
- [ ] **Premier Photovoltaic Medchal Private Limited** (Subsidiary of Premier Energies) - Pending CIN.
- [ ] **Vikram Solar (US) Inc.** (Foreign Subsidiary) - No Indian CIN; assign LEI or jurisdiction identifier.
- [ ] **Hitesh Chimanlal Doshi** (Individual Promoter) - DIN pending verification (do not assign CIN).
- [ ] **Surender Pal Singh Saluja** (Individual Promoter) - DIN pending verification (do not assign CIN).

> [!NOTE]
> Per RegIntel Rule 1 (Scope Discipline) and Rule 4 (Verbatim Evidence Grounding), never guess or invent CIN/ISIN. Keep entities in `PENDING` status or without CIN until verified against the MCA21 company master database.
