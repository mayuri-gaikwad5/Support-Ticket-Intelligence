
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data/evaluation"
RESULT_DIR = DATA_DIR / "priority_results"

PREDICTIONS_FILE = RESULT_DIR / "final_priority_predictions.csv"
DATASET_FILE = DATA_DIR / "classification_evaluation.csv"

SIGNALS = [
    "security",
    "scope",
    "severity",
    "business_impact",
    "workaround",
]


def main():
    predictions = pd.read_csv(PREDICTIONS_FILE)
    dataset = pd.read_csv(DATASET_FILE)

    ticket_details = dataset[
        ["ticket_id", "title", "description"]
        + [f"expected_{signal}" for signal in SIGNALS]
    ]

    df = predictions.merge(
        ticket_details,
        on="ticket_id",
        how="left",
        validate="one_to_one",
    )

    false_reviews = df[
        (df["predicted_priority"] == "Review")
        & (df["expected_priority"] != "Review")
    ].copy()

    columns = [
        "ticket_id",
        "title",
        "description",
        "expected_priority",
        "predicted_priority",
        "rule_fired",
    ]

    for signal in SIGNALS:
        columns.extend([
            f"expected_{signal}",
            signal,
        ])

    audit = false_reviews[columns]

    output_file = RESULT_DIR / "priority_ground_truth_audit.csv"
    audit.to_csv(output_file, index=False)

    print("\nPRIORITY GROUND TRUTH AUDIT")
    print("=" * 55)
    print(f"Tickets selected: {len(audit)}")
    print(f"Saved: {output_file}")

    print("\nFirst 10 tickets with descriptions:")
    print(
        audit.head(10).to_string(index=False)
    )


if __name__ == "__main__":
    main()
