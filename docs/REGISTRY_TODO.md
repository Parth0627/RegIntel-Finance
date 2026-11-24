# RegIntel Finance: Company Registry TODO & Identifier Audit

Per system integrity rules, **CIN (Corporate Identification Number)** and **ISIN (International Securities Identification Number)** must **never be guessed or hallucinated**. When not confirmed by primary regulatory filings (SEBI offer documents / MCA master data), they remain strictly `null` in `data/registry/companies.yaml`.

---

## 1. Verified Pilot Identifiers (4 Companies)

| Company Canonical Name | Sector Group | Verified CIN | Verified ISIN |
|---|---|---|---|
| Waaree Energies Limited | Solar and renewables | `U29299MH1990PLC059468` | `INE739V01019` |
| Premier Energies Limited | Solar and renewables | `U40106TG1995PLC019749` | `INE248U01012` |
| Vikram Solar Limited | Solar and renewables | `U18100WB2005PLC106557` | `INE749R01016` |
| SAEL Industries Limited | Solar and renewables | `U40100DL2008PLC183610` | `INE003N01018` |

---

## 2. Unverified Identifiers Pending Official Regulatory Documents (16 Companies)

The following 16 companies are registered with `cin: null` and `isin: null`. Official values will be populated once their DRHP/RHP filings or MCA filings are officially ingested into the repository:

| # | Company Canonical Name | Sector Group | Pending CIN | Pending ISIN | Source To Verify |
|---|---|---|:---:|:---:|---|
| 1 | Saatvik Green Energy Limited | Solar and renewables | `null` | `null` | SEBI DRHP Filing / MCA |
| 2 | Emmvee Photovoltaic Power Private Limited | Solar and renewables | `null` | `null` | SEBI DRHP Filing / MCA |
| 3 | NTPC Green Energy Limited | Solar and renewables | `null` | `null` | SEBI DRHP Filing / MCA |
| 4 | Hyundai Motor India Limited | Autos and EV | `null` | `null` | SEBI DRHP/RHP Filing / MCA |
| 5 | Ola Electric Mobility Limited | Autos and EV | `null` | `null` | SEBI RHP Filing / MCA |
| 6 | Ather Energy Limited | Autos and EV | `null` | `null` | SEBI DRHP Filing / MCA |
| 7 | Bajaj Housing Finance Limited | Housing and NBFC | `null` | `null` | SEBI RHP Filing / MCA |
| 8 | Aadhar Housing Finance Limited | Housing and NBFC | `null` | `null` | SEBI RHP Filing / MCA |
| 9 | HDB Financial Services Limited | Housing and NBFC | `null` | `null` | SEBI DRHP Filing / MCA |
| 10 | Tata Capital Limited | Housing and NBFC | `null` | `null` | SEBI DRHP Filing / MCA |
| 11 | Swiggy Limited | Consumer and internet | `null` | `null` | SEBI RHP Filing / MCA |
| 12 | Lenskart Solutions Limited | Consumer and internet | `null` | `null` | SEBI DRHP Filing / MCA |
| 13 | Billionbrains Garage Ventures Private Limited | Consumer and internet | `null` | `null` | SEBI DRHP Filing / MCA |
| 14 | Meesho Limited | Consumer and internet | `null` | `null` | SEBI DRHP Filing / MCA |
| 15 | Emcure Pharmaceuticals Limited | Pharma | `null` | `null` | SEBI RHP Filing / MCA |
| 16 | Sai Life Sciences Limited | Pharma | `null` | `null` | SEBI DRHP Filing / MCA |

---

## 3. Ingestion Procedure for Updating Identifiers
When an administrative user uploads a verified DRHP/RHP PDF for any of the above companies:
1. The parser extracts verified CIN/ISIN from the corporate identification page.
2. The entity resolution service compares the extracted CIN with the registry.
3. The registry entry is updated via administrative verification.

