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

from ai_engine.priority.gemini_extractor import ALLOWED_VALUES, extract_impact_signals


DATASET_PATH = (
    ROOT / "data" / "evaluation" / "priority_results"
    / "curated_priority_evaluation.csv"
)
OUTPUT_DIR = ROOT / "data" / "evaluation" / "priority_results"
PREDICTIONS_PATH = OUTPUT_DIR / "curated_gemini_signal_predictions.csv"
METRICS_PATH = OUTPUT_DIR / "curated_priority_signal_metrics.csv"
REPORT_PATH = OUTPUT_DIR / "curated_priority_signal_classification_report.csv"
CONFUSION_DIR = OUTPUT_DIR / "curated_signal_confusion_matrices"

SIGNAL_FIELDS = [
    "security",
    "scope",
    "severity",
    "business_impact",
    "workaround",
]
GEMINI_DELAY_SECONDS = 6.2


def load_dataset():
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATASET_PATH}")

    df = pd.read_csv(DATASET_PATH, keep_default_na=False)
    required = ["ticket_id", "description"] + [
        f"expected_{field}" for field in SIGNAL_FIELDS
    ]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing columns: {missing}")
    if df["ticket_id"].duplicated().any():
        raise ValueError("Dataset contains duplicate ticket IDs.")
    return df


def create_predictions(df):
    data = {
        "ticket_id": df["ticket_id"].astype(str),
        "model_status": ["pending"] * len(df),
        "latency_seconds": [None] * len(df),
        "error": [None] * len(df),
    }
    for field in SIGNAL_FIELDS:
        data[f"expected_{field}"] = df[f"expected_{field}"].astype(str)
        data[f"predicted_{field}"] = [None] * len(df)
        data[f"correct_{field}"] = [None] * len(df)
    data["signal_exact_match"] = [None] * len(df)
    return pd.DataFrame(data)


def load_predictions(df):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if not PREDICTIONS_PATH.exists():
        return create_predictions(df)

    predictions = pd.read_csv(PREDICTIONS_PATH, keep_default_na=False)
    expected_ids = df["ticket_id"].astype(str).tolist()
    existing_ids = predictions["ticket_id"].astype(str).tolist()
    if expected_ids != existing_ids:
        raise ValueError(
            "Existing curated Gemini results do not match the dataset. "
            "They were not overwritten."
        )
    return predictions


def evaluate_tickets(df, predictions):
    total = len(df)
    for index, row in df.iterrows():
        if predictions.at[index, "model_status"] == "classified":
            continue

        ticket_id = str(row["ticket_id"])
        description = row["description"]
        if not isinstance(description, str) or len(description.strip()) < 5:
            predictions.at[index, "model_status"] = "error"
            predictions.at[index, "error"] = "Description is missing or too short."
            predictions.to_csv(PREDICTIONS_PATH, index=False)
            continue

        print(f"\n[{index + 1}/{total}] Extracting signals for {ticket_id}...")
        start = time.perf_counter()
        try:
            extracted = extract_impact_signals(description)
            latency = time.perf_counter() - start

            for field in SIGNAL_FIELDS:
                expected = str(row[f"expected_{field}"])
                predicted = extracted[field]
                predictions.at[index, f"predicted_{field}"] = predicted
                predictions.at[index, f"correct_{field}"] = expected == predicted

            predictions.at[index, "signal_exact_match"] = all(
                predictions.at[index, f"correct_{field}"]
                for field in SIGNAL_FIELDS
            )
            predictions.at[index, "model_status"] = "classified"
            predictions.at[index, "latency_seconds"] = round(latency, 4)
            predictions.at[index, "error"] = ""
            print(
                f"Completed {ticket_id} | "
                f"exact match={predictions.at[index, 'signal_exact_match']} | "
                f"latency={latency:.2f}s"
            )
        except Exception as exc:
            latency = time.perf_counter() - start
            predictions.at[index, "model_status"] = "error"
            predictions.at[index, "latency_seconds"] = round(latency, 4)
            predictions.at[index, "error"] = str(exc)
            print(f"ERROR {ticket_id}: {exc}")

        predictions.to_csv(PREDICTIONS_PATH, index=False)
        if index < total - 1:
            time.sleep(GEMINI_DELAY_SECONDS)

    return predictions


def generate_metrics(predictions):
    successful = predictions[predictions["model_status"] == "classified"].copy()
    failed = predictions[predictions["model_status"] != "classified"].copy()
    if successful.empty:
        print("\nNo successful Gemini predictions; metrics cannot be calculated.")
        print(f"Review errors in: {PREDICTIONS_PATH}")
        return

    metric_rows = []
    report_rows = []
    for field in SIGNAL_FIELDS:
        actual = successful[f"expected_{field}"].astype(str)
        predicted = successful[f"predicted_{field}"].astype(str)
        labels = sorted(ALLOWED_VALUES[field])

        precision, recall, f1, _ = precision_recall_fscore_support(
            actual, predicted, labels=labels, average="macro", zero_division=0
        )
        metric_rows.append({
            "signal": field,
            "accuracy": round(accuracy_score(actual, predicted), 4),
            "macro_precision": round(precision, 4),
            "macro_recall": round(recall, 4),
            "macro_f1": round(f1, 4),
            "correct": int((actual == predicted).sum()),
            "evaluated": len(successful),
        })

        report = classification_report(
            actual, predicted, labels=labels, output_dict=True, zero_division=0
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

        CONFUSION_DIR.mkdir(parents=True, exist_ok=True)
        matrix = confusion_matrix(actual, predicted, labels=labels)
        matrix_df = pd.DataFrame(matrix, index=labels, columns=labels)
        matrix_df.index.name = "expected"
        matrix_df.to_csv(CONFUSION_DIR / f"{field}_confusion_matrix.csv")

    metrics = pd.DataFrame(metric_rows)
    metrics.to_csv(METRICS_PATH, index=False)
    pd.DataFrame(report_rows).to_csv(REPORT_PATH, index=False)

    exact = int(successful["signal_exact_match"].astype(str).str.lower().eq("true").sum())
    avg_latency = pd.to_numeric(successful["latency_seconds"], errors="coerce").mean()

    print("\nCURATED GEMINI PRIORITY-SIGNAL EVALUATION")
    print("=" * 52)
    print(f"Dataset tickets: {len(predictions)}")
    print(f"Successful extractions: {len(successful)}")
    print(f"Failed/pending extractions: {len(failed)}")
    print(f"Five-signal exact matches: {exact}/{len(successful)}")
    print(f"Average extraction latency: {avg_latency:.3f} seconds")
    print("\nPer-signal metrics:")
    print(metrics.to_string(index=False))

    if not failed.empty:
        print("\nFailed/pending tickets:")
        print(failed[["ticket_id", "model_status", "error"]].to_string(index=False))

    print("\nSaved predictions:", PREDICTIONS_PATH)
    print("Saved metrics:", METRICS_PATH)
    print("Saved classification report:", REPORT_PATH)
    print("Saved confusion matrices:", CONFUSION_DIR)


def main():
    df = load_dataset()
    predictions = load_predictions(df)
    print(f"Loaded {len(df)} curated tickets.")
    print("Gemini extracts the five signals; Python assigns priority separately.")
    predictions = evaluate_tickets(df, predictions)
    generate_metrics(predictions)


if __name__ == "__main__":
    main()
