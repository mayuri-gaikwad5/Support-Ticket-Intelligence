
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)

from ai_engine.priority.priority_engine import determine_priority


ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data/evaluation"
RESULT_DIR = DATA_DIR / "priority_results"

DATASET = DATA_DIR / "classification_evaluation.csv"
SIGNALS_FILE = RESULT_DIR / "gemini_priority_signal_predictions.csv"
CATEGORY_FILE = DATA_DIR / "classification_results/gemini_predictions.csv"

OUTPUT_FILE = RESULT_DIR / "final_priority_predictions.csv"
REPORT_FILE = RESULT_DIR / "final_priority_metrics.csv"
CONFUSION_FILE = RESULT_DIR / "final_priority_confusion_matrix.csv"

SIGNALS = [
    "security",
    "scope",
    "severity",
    "business_impact",
    "workaround",
]

LABELS = ["Low", "Medium", "High", "Critical", "Review"]


def main():
    dataset = pd.read_csv(DATASET)
    signals_df = pd.read_csv(SIGNALS_FILE)
    categories_df = pd.read_csv(CATEGORY_FILE)

    if len(dataset) != 120:
        raise ValueError(f"Expected 120 dataset rows, found {len(dataset)}")

    if not (signals_df["model_status"] == "classified").all():
        raise ValueError("Some priority signal predictions are not classified.")

    if not (categories_df["model_status"] == "classified").all():
        raise ValueError("Some category predictions are not classified.")

    merged = (
        dataset[["ticket_id", "expected_category", "expected_priority"]]
        .merge(signals_df, on="ticket_id", validate="one_to_one")
        .merge(
            categories_df[["ticket_id", "predicted_category"]],
            on="ticket_id",
            validate="one_to_one",
        )
    )

    records = []

    for _, row in merged.iterrows():
        signals = {
            signal: row[f"predicted_{signal}"]
            for signal in SIGNALS
        }

        result = determine_priority(
            signals=signals,
            category=row["predicted_category"],
        )

        predicted_priority = result["priority"] or "Review"

        records.append({
            "ticket_id": row["ticket_id"],
            "expected_category": row["expected_category"],
            "predicted_category": row["predicted_category"],
            "expected_priority": row["expected_priority"],
            **signals,
            "predicted_priority": predicted_priority,
            "priority_status": result["status"],
            "rule_fired": result["rule_fired"],
            "priority_correct": (
                predicted_priority == row["expected_priority"]
            ),
        })

    output = pd.DataFrame(records)

    y_true = output["expected_priority"]
    y_pred = output["predicted_priority"]

    accuracy = accuracy_score(y_true, y_pred)

    precision, recall, f1, support = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=LABELS,
        zero_division=0,
    )

    metrics = pd.DataFrame({
        "priority": LABELS,
        "precision": precision,
        "recall": recall,
        "f1_score": f1,
        "support": support,
    })

    matrix = confusion_matrix(y_true, y_pred, labels=LABELS)

    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    output.to_csv(OUTPUT_FILE, index=False)
    metrics.to_csv(REPORT_FILE, index=False)

    pd.DataFrame(
        matrix,
        index=[f"actual_{x}" for x in LABELS],
        columns=[f"predicted_{x}" for x in LABELS],
    ).to_csv(CONFUSION_FILE)

    print("\nFINAL END-TO-END PRIORITY EVALUATION")
    print("=" * 55)
    print(f"Total tickets: {len(output)}")
    print(f"Correct predictions: {int(output['priority_correct'].sum())}")
    print(f"Incorrect predictions: {int((~output['priority_correct']).sum())}")
    print(f"Accuracy: {accuracy:.4f} ({accuracy * 100:.2f}%)")

    print("\nMacro averages:")
    print(f"Precision: {precision_recall_fscore_support(y_true, y_pred, average='macro', zero_division=0)[0]:.4f}")
    print(f"Recall:    {precision_recall_fscore_support(y_true, y_pred, average='macro', zero_division=0)[1]:.4f}")
    print(f"F1-score:  {precision_recall_fscore_support(y_true, y_pred, average='macro', zero_division=0)[2]:.4f}")

    print("\nPer-priority metrics:")
    print(metrics.to_string(index=False))

    print("\nConfusion matrix:")
    print(pd.DataFrame(matrix, index=LABELS, columns=LABELS))

    print("\nIncorrect predictions:")
    print(
        output.loc[
            ~output["priority_correct"],
            [
                "ticket_id",
                "expected_priority",
                "predicted_priority",
                "rule_fired",
            ],
        ].to_string(index=False)
    )

    print("\nSaved files:")
    print(OUTPUT_FILE)
    print(REPORT_FILE)
    print(CONFUSION_FILE)


if __name__ == "__main__":
    main()
