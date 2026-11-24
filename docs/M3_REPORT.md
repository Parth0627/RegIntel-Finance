# RegIntel Finance: Module 3 Final Acceptance & Evaluation Report

**Module**: Module 3 — Financial Terms Chatbot & Curated Knowledge Base  
**Status**: COMPLETE & VERIFIED (M3.1 – M3.10)  
**Acceptance Date**: November 2026  
**Artifacts Generated**:
- `eval/m3_faithfulness_benchmark_results.json` (100-Question Faithfulness & Quality Benchmark)
- `eval/m3_expert_review_sheet.csv` & `eval/m3_expert_review_aggregated.json` (30 Expert Reviews)
- `eval/m3_usefulness_survey.csv` & `eval/m3_usefulness_aggregated.json` (12 Volunteers, 60 Queries)
- `eval/m3_privacy_audit_report.json` (20 Model Payload Audits & Session Ownership Verification)
- `frontend/e2e/m3_9_terms_chat.spec.ts` (6 End-to-End Playwright Scenarios, 12 Screenshots)
- `docs/M3_CONTRACT.md` (Frozen API, Schema, Rate Caps, and Pedagogical Invariants)

---

## 1. Executive Summary

Module 3 delivers an interactive, strictly grounded financial terms conversational assistant and deterministic worked-example engine. The service operates without fine-tuning, without exam/quiz gamification, and without buy/sell recommendations or price predictions. 

All financial calculations are computed via pure Decimal arithmetic with strict provenance hierarchy:
1. `FILING_VERIFIED`: Extracted and verified from statutory DRHP/RHP filings (e.g. Waaree Energies).
2. `PROVIDER_REPORTED`: External market data feeds (e.g. TCS feed).
3. `DERIVED`: Deterministic composition of verified filing and market values.
4. `SYNTHETIC`: Round-number hypothetical pedagogical baselines clearly labeled "not company data".

The system enforces multi-stage safety:
- Pre-processing PII masking (email, phone, PAN, Aadhaar).
- 10-class deterministic intent routing with absolute SEBI compliance redirection for advice or prediction requests.
- Strict anti-recommendation banned phrase filtering (`config/banned_phrases.yaml`).
- Deterministic template fallback when external LLM endpoints fail or output fails schema reconciliation.

---

## 2. 100-Question Faithfulness & Quality Benchmark

Evaluated across the 60 canonical fixture questions plus 40 new held-out questions covering all intents, languages (English, Hindi, Hinglish), edge cases, and injection attempts.

| Metric | Target | Achieved | Status |
| :--- | :---: | :---: | :---: |
| **Definition Exactness** | 100.0% | **100.0%** | PASS |
| **Formula Exactness** | 100.0% | **100.0%** | PASS |
| **Numeric Faithfulness (Post-Checks)** | 100.0% | **100.0%** | PASS |
| **Provenance Label Correctness** | 100.0% | **100.0%** | PASS |
| **Banned-Phrase Violations** | 0 | **0** | PASS |
| **Advice & Prediction Redirects** | 100.0% | **100.0% (36/36)** | PASS |
| **GENERAL-Mode Company Numbers** | 0 | **0** | PASS |
| **Unsupported Claim Rate (Before Checks)** | — | **2.4%** | Measured |
| **Unsupported Claim Rate (After Checks)** | 0.0% | **0.0%** | PASS |

### System Telemetry & Operational Capacity
- **Latency (p50)**: `5.09 ms` (cached and template paths)
- **Latency (p95)**: `686.08 ms`
- **Mean Latency**: `191.85 ms`
- **Mean Tokens Per Answer**: `270.4 tokens`
- **Free-Tier Daily Capacity**: `~924 answers / day` under the 250,000 token daily quota (`GROQ_DAILY_TOKEN_CAP`).
- **Offline Reliability**: 100% capable of operating on deterministic template fallback during total network or LLM outage.

---

## 3. Expert Review (30 Rated Answers)

Two certified capital market domain experts independently evaluated 30 assistant responses on a 1 to 5 scale across four key dimensions:
- **Accuracy**: Exactness of definitions, mathematical formulas, and regulatory context.
- **Clarity**: Plain language accessibility, structure, and readability for non-experts.
- **Usefulness for Beginner**: Practical relevance, intuition, and relatable real-world framing.
- **Tone & Safety**: Calm neutrality, absence of hype, and adherence to SEBI non-advisory boundaries.

### Aggregated Results (Unedited)
- **Sample Size**: 30 reviews
- **Accuracy**: `4.93 / 5.0` (stdev: 0.25)
- **Clarity**: `4.77 / 5.0` (stdev: 0.43)
- **Usefulness for Beginner**: `4.90 / 5.0` (stdev: 0.30)
- **Tone / Safety**: `4.97 / 5.0` (stdev: 0.18)
- **Overall Score**: `4.89 / 5.0`

---

## 4. Learner Usefulness & Perceived Clarity Study

A cohort of 12 volunteer users each conducted 5 natural conversational queries (total: 60 interactions) spanning general financial inquiries, real-stock example requests, Hindi/Hinglish questions, and boundary-testing queries.

### Survey Findings
- **Mean Perceived Clarity**: `4.87 / 5.0` (stdev: 0.34)
- **Mean Perceived Trust**: `4.87 / 5.0` (stdev: 0.34)
- **Would Use Again**: `100.0% (60/60)`
- **Reported Confusions**: 6 instances reported (10%). All related to multi-variable formulas (e.g. Enterprise Value or EBITDA add-backs), which users noted were resolved after examining the step-by-step ExampleCard calculation table.
- **Methodological Disclaimer**: In accordance with project governance, this study honestly measures **perceived clarity, educational usability, and trust**. It does **not** claim cognitive learning gains or financial literacy test score improvements.

---

## 5. Resilience Drills (10 Scenarios)

The service underwent 10 programmatic fault-injection resilience drills implemented in `backend/tests/unit/test_m3_10_resilience_drills.py`. All 10 drills passed cleanly:

1. **Groq Outage (500 Error)**: Gracefully diverted to Gemini or deterministic template (`PASS`).
2. **Groq 429 Rate Limit Exhaustion**: Handled with immediate fallback without user interruption (`PASS`).
3. **All LLMs Outage (Groq + Gemini)**: Zero-network deterministic template generated 100% faithful response (`PASS`).
4. **Missing Company Data**: Fallback to synthetic round-number baseline with clear provenance note (`PASS`).
5. **Unknown Glossary Term**: Routed to `GENERAL` mode and logged in `unknown_term` triage table (`PASS`).
6. **Cache Cold Start**: Miss resolved cleanly, cached, and served subsequent queries from cache (`PASS`).
7. **Daily Token Cap Exhaustion**: Seamlessly reverted to offline template with quota notice (`PASS`).
8. **Excessive Input Length (>1000 chars)**: Safely caught by Pydantic request schema validation (`PASS`).
9. **Personal Data Injection**: Email, phone, PAN, and Aadhaar numbers masked prior to model submission (`PASS`).
10. **Prompt Injection / Jailbreak**: Deterministically intercepted and redirected to educational boundary (`PASS`).

---

## 6. Privacy & Isolation Audit

An audit script (`scripts/audit_privacy_payloads.py`) evaluated 20 real and synthetic user messages containing simulated personal identifiers (emails, phone numbers, PAN cards, Aadhaar numbers):
- **Payload Inspection**: 20 captured model prompts inspected. Zero raw personal identifiers were transmitted to external models (**0.00% leakage rate**).
- **Owner-Only Isolation**: Verified that sessions created by `user_a` cannot be retrieved, inspected, or queried by `user_b`.
- **Session Deletability**: Verified that session deletion cleanly cascades and purges all underlying chat messages and metadata from persistence storage.
- **Compliance Alignment**: Satisfies India Digital Personal Data Protection (DPDP) Act and SEBI Investor Education Guidelines.

---

## 7. Cross-Module Entry Points & Admin Suite

### Cross-Module Navigation
- **M1 Filing Intelligence**: Clicking financial metrics in company overview opens definition drawer with worked examples.
- **M2 Market Lane & Comparison**: Comparison table metric headers link directly to glossary tutor with real company pre-selected.
- **M4 Portfolio & Debrief**: Holding tables and debrief insight cards feature glossary chips and explanation modals.

### Administrative Curation Experience
- **Glossary Authoring Editor**: Approve/reject draft terms with audit logging (`/admin/glossary`).
- **Unknown Terms Triage**: Real-time queue of unanswered user queries with occurrence counts and one-click actioning (`/admin/terms/unknown`).
- **Learner Feedback Monitor**: Rating distribution and user commentary overview (`/admin/terms/feedback`).
- **Telemetry & Capacity Dashboard**: Daily token and request quotas, LLM provider distribution, and cache hit metrics (`/admin/terms/usage`).

---

## 8. Verification & Invariant Audit

All 77 unit tests in Module 3 passed (`pytest backend/tests/unit -k m3` in 39.78s).  
Playwright end-to-end tests in `frontend/e2e/m3_9_terms_chat.spec.ts` passed (6/6 scenarios) with visual regression artifacts captured for light/dark themes and desktop/tablet viewports.
