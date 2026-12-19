
import sys
import time
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ai_engine.priority.gemini_extractor import (
    ALLOWED_VALUES,
    extract_impact_signals,
)


DATASET_PATH = ROOT / "data" / "evaluation" / "classification_evaluation.csv"

OUTPUT_DIR = ROOT / "data" / "evaluation" / "priority_results"
PREDICTIONS_PATH = OUTPUT_DIR / "gemini_priority_signal_predictions.csv"
BACKUP_PATH = OUTPUT_DIR / "gemini_priority_signal_predictions_before_retry.csv"

METRICS_PATH = OUTPUT_DIR / "priority_signal_metrics.csv"
REPORT_PATH = OUTPUT_DIR / "priority_signal_classification_report.csv"
CONFUSION_DIR = OUTPUT_DIR / "confusion_matrices"

GEMINI_DELAY_SECONDS = 6.2

SIGNAL_FIELDS = [
    "security",
    "scope",
    "severity",
    "business_impact",
    "workaround",
]


def load_dataset():
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATASET_PATH}")

    df = pd.read_csv(DATASET_PATH)

    required_columns = [
        "ticket_id",
        "description",
        "expected_security",
        "expected_scope",
        "expected_severity",
        "expected_business_impact",
        "expected_workaround",
    ]

    missing = [column for column in required_columns if column not in df.columns]

    if missing:
        raise ValueError(f"Dataset is missing columns: {missing}")

    if df["ticket_id"].duplicated().any():
        raise ValueError("Dataset contains duplicate ticket IDs.")

    return df


def create_empty_predictions(df):
    predictions = pd.DataFrame({
        "ticket_id": df["ticket_id"],
        "model_status": "pending",
        "latency_seconds": None,
        "error": None,
    })

    for field in SIGNAL_FIELDS:
        predictions[f"expected_{field}"] = df[f"expected_{field}"]
        predictions[f"predicted_{field}"] = None
        predictions[f"correct_{field}"] = None

    predictions["signal_exact_match"] = None

    return predictions


def load_or_create_predictions(df):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if not PREDICTIONS_PATH.exists():
        return create_empty_predictions(df)

    predictions = pd.read_csv(PREDICTIONS_PATH)

    expected_ids = df["ticket_id"].astype(str).tolist()
    existing_ids = predictions["ticket_id"].astype(str).tolist()

    if expected_ids != existing_ids:
        raise ValueError(
            "Existing prediction file does not match the current dataset. "
            "Do not overwrite it automatically."
        )

    return predictions


def evaluate_tickets(df, predictions):
    total = len(df)

    for index, row in df.iterrows():
        ticket_id = str(row["ticket_id"])
        current_status = predictions.at[index, "model_status"]

        # Keep successful predictions. Retry only pending or failed rows.
        if current_status == "classified":
            continue

        description = row["description"]

        if not isinstance(description, str) or len(description.strip()) < 5:
            predictions.at[index, "model_status"] = "error"
            predictions.at[index, "error"] = (
                "Ticket description is missing or too short."
            )
            predictions.to_csv(PREDICTIONS_PATH, index=False)
            print(f"[{index + 1}/{total}] {ticket_id}: invalid description")
            continue

        print(f"\n[{index + 1}/{total}] Evaluating {ticket_id}...")

        start_time = time.perf_counter()

        try:
            # Match production: extractor receives description only.
            extracted = extract_impact_signals(description)

            latency = time.perf_counter() - start_time

            for field in SIGNAL_FIELDS:
                expected = str(row[f"expected_{field}"]).strip()
                predicted = extracted[field]

                predictions.at[index, f"predicted_{field}"] = predicted
                predictions.at[index, f"correct_{field}"] = (
                    expected == predicted
                )

            all_correct = all(
                predictions.at[index, f"correct_{field}"]
                for field in SIGNAL_FIELDS
            )

            predictions.at[index, "signal_exact_match"] = all_correct
            predictions.at[index, "latency_seconds"] = round(latency, 4)
            predictions.at[index, "model_status"] = "classified"
            predictions.at[index, "error"] = None

            print(
                f"Completed: {ticket_id} | "
                f"Exact match: {all_correct} | "
                f"Latency: {latency:.2f}s"
            )

        except Exception as exc:
            latency = time.perf_counter() - start_time

            predictions.at[index, "model_status"] = "error"
            predictions.at[index, "latency_seconds"] = round(latency, 4)
            predictions.at[index, "error"] = str(exc)

            print(f"ERROR: {ticket_id} | {exc}")

        # Save after every ticket so progress is not lost.
        predictions.to_csv(PREDICTIONS_PATH, index=False)

        # Respect the configured delay between API requests.
        if index < total - 1:
            time.sleep(GEMINI_DELAY_SECONDS)

    return predictions


def generate_metrics(predictions):
    successful = predictions[
        predictions["model_status"] == "classified"
    ].copy()

    if successful.empty:
        print("\nNo successful predictions. Metrics cannot be generated.")
        return

    metric_rows = []
    report_rows = []

    for field in SIGNAL_FIELDS:
        expected_column = f"expected_{field}"
        predicted_column = f"predicted_{field}"

        actual = successful[expected_column].astype(str)
        predicted = successful[predicted_column].astype(str)

        accuracy = accuracy_score(actual, predicted)

        precision, recall, f1, support = precision_recall_fscore_support(
            actual,
            predicted,
            labels=sorted(ALLOWED_VALUES[field]),
            average="macro",
            zero_division=0,
        )

        metric_rows.append({
            "signal": field,
            "accuracy": round(accuracy, 4),
            "macro_precision": round(precision, 4),
            "macro_recall": round(recall, 4),
            "macro_f1": round(f1, 4),
            "correct": int((actual == predicted).sum()),
            "total": len(successful),
        })

        report = classification_report(
            actual,
            predicted,
            labels=sorted(ALLOWED_VALUES[field]),
            output_dict=True,
            zero_division=0,
        )

        for label, values in report.items():
            if isinstance(values, dict):
                report_rows.append({
                    "signal": field,
                    "label": label,
                    "precision": round(values["precision"], 4),
                    "recall": round(values["recall"], 4),
                    "f1_score": round(values["f1-score"], 4),
                    "support": int(values["support"]),
                })

        # Save one confusion matrix per signal.
        labels = sorted(ALLOWED_VALUES[field])

        matrix = confusion_matrix(
            actual,
            predicted,
            labels=labels,
        )

        CONFUSION_DIR.mkdir(parents=True, exist_ok=True)

        matrix_df = pd.DataFrame(
            matrix,
            index=labels,
            columns=labels,
        )

        matrix_df.index.name = "actual"
        matrix_df.to_csv(CONFUSION_DIR / f"{field}_confusion_matrix.csv")

    metrics_df = pd.DataFrame(metric_rows)
    metrics_df.to_csv(METRICS_PATH, index=False)

    pd.DataFrame(report_rows).to_csv(REPORT_PATH, index=False)

    exact_matches = int(successful["signal_exact_match"].sum())
    successful_count = len(successful)
    total_tickets = len(predictions)
    failed_count = int((predictions["model_status"] == "error").sum())

    average_latency = successful["latency_seconds"].mean()

    print("\n========== PRIORITY SIGNAL EVALUATION ==========")
    print(f"Total tickets: {total_tickets}")
    print(f"Successful predictions: {successful_count}")
    print(f"Failed predictions: {failed_count}")

    print("\nPer-signal metrics:")
    print(metrics_df.to_string(index=False))

    print("\nOverall five-signal exact match:")
    print(
        f"{exact_matches}/{successful_count} "
        f"({exact_matches / successful_count:.2%})"
    )

    print(f"\nAverage Gemini latency: {average_latency:.4f} seconds")

    print("\nSaved evaluation files:")
    print(PREDICTIONS_PATH)
    print(METRICS_PATH)
    print(REPORT_PATH)
    print(CONFUSION_DIR)


def main():
    print("Loading priority evaluation dataset...")

    df = load_dataset()
    predictions = load_or_create_predictions(df)

    print(f"Total tickets: {len(df)}")
    print(f"Model: Gemini priority signal extractor")

    predictions = evaluate_tickets(df, predictions)

    generate_metrics(predictions)


if __name__ == "__main__":
    main()
