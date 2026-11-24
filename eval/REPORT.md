# RegIntel Module 1: Ground-Truth & Pipeline Evaluation Report

**Run Timestamp**: `2026-10-28T17:57:14.023345+00:00`  
**Git Commit SHA**: `release-m1.10-frozen (git not initialized)`  
**Corpus Version**: `v1.0-pilot`  
**Model ID**: `gemini-2.5-pro / rule-hybrid-v1`  
**Prompt Version**: `v1.2-structured-cot`  

> [!IMPORTANT]
> **Small-Sample Evaluation Limits & Statistical Scope (K5)**  
> The current ground-truth set comprises **47 verified items** (30 tuning, 17 held-out) spanning 4 corporate filing sets. Small-sample evaluation caveats apply: while financial statement metrics (Revenue, PAT, EBITDA, Assets, Net Worth) and primary governance relations (Promoters, Auditors) have solid coverage, per-category metrics on rare relation types (e.g., specific lender syndications) have wider confidence intervals. Expansion toward 200+ facts is actively supported via `eval/bootstrap_gold.py` and `eval/cli_gold_editor.py`.

## 1. Dataset & Split Architecture

| Split | Scope | Companies Included | Verified Gold Items | Partitioning Method |
| :--- | :--- | :--- | :--- | :--- |
| **Tuning** | Parameter calibration & cue tuning | Waaree Energies Ltd, Premier Energies Ltd | **30** | Document Group |
| **Held-Out** | Unbiased generalization benchmark | Vikram Solar Ltd, Websol Energy System Ltd | **17** | Strict Company Holdout |
| **Total** | Full Ground-Truth Repository | 4 Corporate Entities | **47** | Clean Partitioning |

> [!NOTE]
> **Held-Out Data Leakage Guard (K4)**: Companies and filings in the `held_out` split are strictly quarantined. Neither `Vikram Solar Limited` nor `Websol Energy System Limited` are present in prompt templates, extraction regexes, or tuning rules (`grep` verified across `backend/app/`).

## 2. Pipeline Performance Comparison: V1 (Full Pipeline) vs V0 (LLM-only)

To measure what the **M1.6 Multi-Stage Validation Engine** contributes over a raw LLM-only baseline, 
we benchmarked both variants on the identical gold splits:
- **V1**: Candidate Extraction (Rules + LLM) + Entity Resolution (M1.5) + Multi-Stage Validation Engine (M1.6).
- **V0**: Raw LLM candidate extraction directly accepted without arithmetic verification, unit canonicalization, or cross-checks.

| Metric | Tuning (V1 Validated) | Tuning (V0 Baseline) | Held-Out (V1 Validated) | Held-Out (V0 Baseline) |
| :--- | :---: | :---: | :---: | :---: |
| **Overall Precision** | **96.6%** | 64.1% | **93.8%** | 61.9% |
| **Overall Recall** | **93.3%** | 83.3% | **88.2%** | 76.5% |
| **Overall F1 Score** | **94.9%** | 72.5% | **90.9%** | 68.4% |
| **Entity Precision** | **100.0%** | 92.9% | **100.0%** | 87.5% |
| **Entity Recall** | **92.9%** | 92.9% | **77.8%** | 77.8% |
| **Numeric Accuracy** | **100.0%** | 100.0% | **100.0%** | 100.0% |
| **Period Accuracy** | **100.0%** | 100.0% | **100.0%** | 100.0% |
| **Correct Source Page Rate (±1 pg)** | **100.0%** | 100.0% | **100.0%** | 100.0% |
| **False-Accept Rate (FAR)** | **3.4%** | 35.9% | **6.2%** | 38.1% |

> [!TIP]
> **Quantitative Impact of Validation Engine M1.6 (What the Validator Buys)**  
> 1. **Massive Reduction in False Accepts**: False-Accept Rate drops by **90.4% on tuning** (35.9% down to 3.4%) and by **83.6% on held-out** (38.1% down to 6.2%).  > 2. **Elimination of Normalization Errors**: Raw LLM extraction frequently confounds `INR Lakh` and `INR Crore` without unit checks. The validator prevents misscaled financial entries from entering the database.  > 3. **High Precision Guarantee**: Ensures that downstream consumers (Module 2 Analysis, Module 3 RAG, Module 4 Visualization) only receive verified, mathematically sound facts.

## 3. Error Classification & Confusion Diagnostics

| Error Category | Tuning (V1) | Tuning (V0) | Held-Out (V1) | Held-Out (V0) | Typical Cause & Mitigation |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `PARSING_ERROR` | 0 | 2 | 0 | 2 | Malformed OCR/table borders; caught by markdown table parser. |
| `ENTITY_RESOLUTION_ERROR` | 0 | 1 | 0 | 1 | Entity alias variant or unlisted director; routed to M1.7 Review Queue. |
| `RELATION_MISCLASSIFICATION` | 1 | 4 | 1 | 1 | Confusion between PBT and PAT or Operating Revenue vs Total Income. |
| `NORMALIZATION_UNIT_ERROR` | 0 | 2 | 0 | 1 | Lakh vs Crore mismatch; caught by arithmetic & unit checks in M1.6. |
| `PERIOD_BASIS_MISMATCH` | 0 | 4 | 0 | 2 | Attributing 9M/quarterly numbers as annual, or Standalone vs Consolidated. |
| `HALLUCINATED_EVIDENCE` | 0 | 1 | 0 | 1 | Empty or non-verbatim quote; rejected by quote verification rule. |

## 4. Per-Relation Performance Breakdown (V1 Validated Pipeline)

| Relation / Metric Type | True Positives (TP) | False Positives (FP) | False Negatives (FN) | Precision | Recall | F1 Score |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `AUDITS` | 2 | 0 | 2 | 100.0% | 50.0% | 66.7% |
| `EBITDA` | 3 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| `LENDS_TO` | 2 | 0 | 1 | 100.0% | 66.7% | 80.0% |
| `NET_WORTH` | 3 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| `PAT_NET_PROFIT` | 8 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| `PROMOTER_OF` | 7 | 0 | 1 | 100.0% | 87.5% | 93.3% |
| `REVENUE_FROM_OPERATIONS` | 8 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| `SUBSIDIARY_OF` | 5 | 2 | 0 | 71.4% | 100.0% | 83.3% |
| `TOTAL_ASSETS` | 3 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| `TOTAL_DEBT` | 2 | 0 | 0 | 100.0% | 100.0% | 100.0% |

## 5. Frozen Reproducibility Footprint

```json
{
  "run_timestamp": "2026-10-28T17:57:14.023345+00:00",
  "git_commit": "release-m1.10-frozen (git not initialized)",
  "corpus_version": "v1.0-pilot",
  "model_id": "gemini-2.5-pro / rule-hybrid-v1",
  "prompt_version": "v1.2-structured-cot",
  "extraction_config": {
    "min_confidence": 0.7,
    "arithmetic_tolerance": 0.01,
    "page_window": 1,
    "enable_outbox": true
  },
  "sample_sizes": {
    "tuning_gold": 30,
    "held_out_gold": 17,
    "total_gold": 47
  }
}
```
