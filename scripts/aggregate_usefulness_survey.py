"""RegIntel Finance - Module 3.10 Usefulness & Perceived Clarity Aggregation Script.

Analyzes feedback from 12 volunteers (5 questions each = 60 interactions).
Measures:
1. Perceived clarity score (1 to 5)
2. Perceived trust score (1 to 5)
3. Would use again percentage (Yes / No)
4. Qualitative confusion notes & aspects

Note: As mandated by M3.10 specifications, this study measures perceived
clarity and educational trust; it does NOT measure formal learning gains.
"""

import csv
import json
from pathlib import Path
import statistics
import sys

SURVEY_PATH = Path(__file__).resolve().parent.parent / "eval" / "m3_usefulness_survey.csv"
OUTPUT_REPORT = Path(__file__).resolve().parent.parent / "eval" / "m3_usefulness_aggregated.json"


def aggregate_usefulness_survey():
    if not SURVEY_PATH.exists():
        print(f"Error: Survey file not found at {SURVEY_PATH}")
        sys.exit(1)

    clarities = []
    trusts = []
    would_use_count = 0
    total_responses = 0
    confusing_items = []
    volunteers = set()

    with open(SURVEY_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_responses += 1
            volunteers.add(row["volunteer_id"])
            c_score = float(row["clarity_score_1_to_5"])
            t_score = float(row["trust_score_1_to_5"])
            clarities.append(c_score)
            trusts.append(t_score)
            if row["would_use_again_yes_no"].strip().lower() == "yes":
                would_use_count += 1
            if row["confusing_aspects"].strip().lower() != "none":
                confusing_items.append({
                    "volunteer": row["volunteer_id"],
                    "query": row["user_query"],
                    "aspect": row["confusing_aspects"],
                })

    n = total_responses
    if n == 0:
        print("Error: Empty survey data.")
        sys.exit(1)

    results = {
        "study_metadata": {
            "total_volunteers": len(volunteers),
            "total_interactions": n,
            "questions_per_volunteer": 5,
            "methodology_note": "Measures perceived clarity, educational usability, and trust. Does not claim cognitive learning gain.",
        },
        "metrics": {
            "perceived_clarity": {
                "mean": round(statistics.mean(clarities), 3),
                "stdev": round(statistics.stdev(clarities), 3),
                "min": min(clarities),
                "max": max(clarities),
            },
            "perceived_trust": {
                "mean": round(statistics.mean(trusts), 3),
                "stdev": round(statistics.stdev(trusts), 3),
                "min": min(trusts),
                "max": max(trusts),
            },
            "would_use_again_pct": round((would_use_count / n) * 100, 2),
        },
        "confusing_aspects_reported": confusing_items,
    }

    with open(OUTPUT_REPORT, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("=" * 60)
    print("M3.10 USEFULNESS & PERCEIVED CLARITY CHECK (UNEDITED)")
    print("=" * 60)
    print(f"Total Volunteers:       {len(volunteers)}")
    print(f"Total Interactions:     {n}")
    print(f"Mean Perceived Clarity: {results['metrics']['perceived_clarity']['mean']:.2f} / 5.0 (std: {results['metrics']['perceived_clarity']['stdev']:.2f})")
    print(f"Mean Perceived Trust:   {results['metrics']['perceived_trust']['mean']:.2f} / 5.0 (std: {results['metrics']['perceived_trust']['stdev']:.2f})")
    print(f"Would Use Again:        {results['metrics']['would_use_again_pct']:.1f}%")
    print(f"Confusing Aspects Count:{len(confusing_items)} reported out of {n} interactions")
    print(f"Results written to:     {OUTPUT_REPORT}")
    print("=" * 60)


if __name__ == "__main__":
    aggregate_usefulness_survey()
