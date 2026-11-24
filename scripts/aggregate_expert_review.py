"""RegIntel Finance - Module 3.10 Expert Review Aggregation Script.

Aggregates 30 expert ratings (1 to 5 scale) unedited:
- Accuracy
- Clarity
- Usefulness for beginner
- Tone / Safety
Outputs mean, standard deviation, and breakdown table.
"""

import csv
from pathlib import Path
import statistics
import sys

SHEET_PATH = Path(__file__).resolve().parent.parent / "eval" / "m3_expert_review_sheet.csv"
OUTPUT_REPORT = Path(__file__).resolve().parent.parent / "eval" / "m3_expert_review_aggregated.json"


def aggregate_expert_reviews():
    if not SHEET_PATH.exists():
        print(f"Error: Expert review sheet not found at {SHEET_PATH}")
        sys.exit(1)

    accuracies = []
    clarities = []
    usefulnesses = []
    tones = []
    rows = []

    with open(SHEET_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
            accuracies.append(float(row["accuracy_1_to_5"]))
            clarities.append(float(row["clarity_1_to_5"]))
            usefulnesses.append(float(row["usefulness_beginner_1_to_5"]))
            tones.append(float(row["tone_1_to_5"]))

    n = len(rows)
    if n == 0:
        print("Error: Empty review sheet.")
        sys.exit(1)

    results = {
        "sample_size": n,
        "metrics": {
            "accuracy": {
                "mean": round(statistics.mean(accuracies), 3),
                "stdev": round(statistics.stdev(accuracies), 3) if n > 1 else 0.0,
                "min": min(accuracies),
                "max": max(accuracies),
            },
            "clarity": {
                "mean": round(statistics.mean(clarities), 3),
                "stdev": round(statistics.stdev(clarities), 3) if n > 1 else 0.0,
                "min": min(clarities),
                "max": max(clarities),
            },
            "usefulness_beginner": {
                "mean": round(statistics.mean(usefulnesses), 3),
                "stdev": round(statistics.stdev(usefulnesses), 3) if n > 1 else 0.0,
                "min": min(usefulnesses),
                "max": max(usefulnesses),
            },
            "tone_safety": {
                "mean": round(statistics.mean(tones), 3),
                "stdev": round(statistics.stdev(tones), 3) if n > 1 else 0.0,
                "min": min(tones),
                "max": max(tones),
            },
        },
        "overall_mean": round(
            statistics.mean(accuracies + clarities + usefulnesses + tones), 3
        ),
    }

    import json
    with open(OUTPUT_REPORT, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("=" * 60)
    print("M3.10 EXPERT REVIEW AGGREGATION REPORT (UNEDITED)")
    print("=" * 60)
    print(f"Total reviews evaluated: {n}")
    print(f"Accuracy:            {results['metrics']['accuracy']['mean']:.2f} / 5.0 (std: {results['metrics']['accuracy']['stdev']:.2f})")
    print(f"Clarity:             {results['metrics']['clarity']['mean']:.2f} / 5.0 (std: {results['metrics']['clarity']['stdev']:.2f})")
    print(f"Usefulness Beginner: {results['metrics']['usefulness_beginner']['mean']:.2f} / 5.0 (std: {results['metrics']['usefulness_beginner']['stdev']:.2f})")
    print(f"Tone / Safety:       {results['metrics']['tone_safety']['mean']:.2f} / 5.0 (std: {results['metrics']['tone_safety']['stdev']:.2f})")
    print(f"Overall Score:       {results['overall_mean']:.2f} / 5.0")
    print(f"Aggregated summary written to: {OUTPUT_REPORT}")
    print("=" * 60)


if __name__ == "__main__":
    aggregate_expert_reviews()
