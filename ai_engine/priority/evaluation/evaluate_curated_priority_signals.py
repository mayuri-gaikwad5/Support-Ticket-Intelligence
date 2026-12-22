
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

OUTPUT_DIR = ROOT / "data" / "evaluation" / "priority_results"

DATASET_PATH = OUTPUT_DIR / "curated_priority_evaluation_final.csv"
AUDITED_DATASET_PATH = OUTPUT_DIR / "curated_priority_evaluation_audited.csv"

PREDICTIONS_PATH = OUTPUT_DIR / "final_gemini_signal_predictions.csv"
METRICS_PATH = OUTPUT_DIR / "final_priority_signal_metrics.csv"
REPORT_PATH = OUTPUT_DIR / "final_priority_signal_classification_report.csv"
CONFUSION_DIR = OUTPUT_DIR / "final_signal_confusion_matrices"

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
        raise FileNotFoundError(
            f"Final annotation dataset not found: {DATASET_PATH}"
        )

    if not AUDITED_DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Previous audited dataset not found: {AUDITED_DATASET_PATH}"
        )

    df = pd.read_csv(DATASET_PATH, keep_default_na=False)
    audited = pd.read_csv(
        AUDITED_DATASET_PATH,
        keep_default_na=False,
    )

    required = [
        "ticket_id",
        "description",
        "expected_priority",
    ] + [f"expected_{field}" for field in SIGNAL_FIELDS]

    missing = [column for column in required if column not in df.columns]

    if missing:
        raise ValueError(f"Final dataset is missing columns: {missing}")

    if df.empty:
        raise ValueError("Final annotation dataset is empty.")

    if len(df) != 25:
        raise ValueError(f"Expected 25 tickets, found {len(df)}.")

    if df["ticket_id"].duplicated().any():
        raise ValueError("Final dataset contains duplicate ticket IDs.")

    if df["description"].astype(str).str.strip().eq("").any():
        raise ValueError("Final dataset contains empty descriptions.")

    if df["ticket_id"].astype(str).tolist() != (
        audited["ticket_id"].astype(str).tolist()
    ):
        raise ValueError(
            "Final and audited datasets contain different ticket IDs "
            "or ticket ordering."
        )

    if df["expected_priority"].astype(str).tolist() != (
        audited["expected_priority"].astype(str).tolist()
    ):
        raise ValueError(
            "Priority labels changed between audited and final datasets."
        )

    for field in SIGNAL_FIELDS:
        column = f"expected_{field}"
        allowed = ALLOWED_VALUES[field]
        invalid = sorted(set(df[column].astype(str)) - allowed)

        if invalid:
            raise ValueError(
                f"Invalid expected values for {field}: {invalid}. "
                f"Allowed values: {sorted(allowed)}"
            )

    changed_fields = []

    for field in SIGNAL_FIELDS:
        column = f"expected_{field}"

        changed_ids = df.loc[
            df[column].astype(str) != audited[column].astype(str),
            "ticket_id",
        ].astype(str).tolist()

        changed_fields.extend(
            (ticket_id, field) for ticket_id in changed_ids
        )

    expected_changes = {
        ("EVAL-001", "business_impact"),
        ("EVAL-005", "severity"),
        ("EVAL-006", "severity"),
        ("EVAL-007", "severity"),
        ("EVAL-009", "severity"),
        ("EVAL-011", "severity"),
        ("EVAL-015", "severity"),
        ("EVAL-020", "business_impact"),
        ("EVAL-021", "scope"),
    }

    if set(changed_fields) != expected_changes:
        raise ValueError(
            "Final annotation changes do not match the nine reviewed "
            f"corrections. Found: {sorted(changed_fields)}"
        )

    print("Dataset verification passed.")
    print("Ticket count: 25")
    print("Annotation corrections verified: 9")
    print("Priority labels changed: 0")

    return df


def create_predictions(df):
    data = {
        "ticket_id": df["ticket_id"].astype(str).tolist(),
        "model_status": ["pending"] * len(df),
        "latency_seconds": [""] * len(df),
        "error": [""] * len(df),
    }

    for field in SIGNAL_FIELDS:
        data[f"expected_{field}"] = (
            df[f"expected_{field}"].astype(str).tolist()
        )
        data[f"predicted_{field}"] = [""] * len(df)
        data[f"correct_{field}"] = [""] * len(df)

    data["signal_exact_match"] = [""] * len(df)

    return pd.DataFrame(data, dtype=str)


def save_predictions(predictions):
    # All prediction columns are stored consistently as strings.
    predictions = predictions.fillna("").astype(str)
    predictions.to_csv(PREDICTIONS_PATH, index=False)


def load_predictions(df):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if not PREDICTIONS_PATH.exists():
        return create_predictions(df)

    # dtype=str prevents pandas from inferring Boolean or numeric columns.
    predictions = pd.read_csv(
        PREDICTIONS_PATH,
        dtype=str,
        keep_default_na=False,
    )

    expected_ids = df["ticket_id"].astype(str).tolist()

    if "ticket_id" not in predictions.columns:
        raise ValueError(
            "Existing final prediction file has no ticket_id."
        )

    existing_ids = predictions["ticket_id"].astype(str).tolist()

    if expected_ids != existing_ids:
        raise ValueError(
            "Existing final Gemini results do not match the final dataset. "
            "Existing results were not overwritten."
        )

    required_columns = list(create_predictions(df).columns)

    missing = [
        column for column in required_columns
        if column not in predictions.columns
    ]

    if missing:
        raise ValueError(
            f"Existing final prediction file is missing columns: {missing}"
        )

    if len(predictions) != len(df):
        raise ValueError(
            "Existing prediction file has an unexpected row count."
        )

    # Verify that saved expected labels match the finalized dataset.
    for field in SIGNAL_FIELDS:
        column = f"expected_{field}"

        if (
            predictions[column].astype(str).tolist()
            != df[column].astype(str).tolist()
        ):
            raise ValueError(
                f"Saved expected labels for {field} differ from the "
                "final dataset. Existing results were not overwritten."
            )

    # Normalize older CSV values before any new assignments.
    predictions = predictions.fillna("").astype(str)

    return predictions


def evaluate_tickets(df, predictions):
    total = len(df)

    for index, row in df.iterrows():

        if predictions.at[index, "model_status"] == "classified":
            print(
                f"\n[{index + 1}/{total}] "
                f"Skipping {row['ticket_id']} - already classified."
            )
            continue

        ticket_id = str(row["ticket_id"])
        description = str(row["description"])

        print(
            f"\n[{index + 1}/{total}] "
            f"Extracting signals for {ticket_id}..."
        )

        start = time.perf_counter()

        try:
            # Same production Gemini extraction function.
            extracted = extract_impact_signals(description)

            latency = time.perf_counter() - start

            for field in SIGNAL_FIELDS:
                expected = str(row[f"expected_{field}"])
                predicted = str(extracted[field])

                predictions.at[index, f"predicted_{field}"] = predicted
                predictions.at[index, f"correct_{field}"] = (
                    "True" if expected == predicted else "False"
                )

            all_correct = all(
                predictions.at[index, f"correct_{field}"] == "True"
                for field in SIGNAL_FIELDS
            )

            predictions.at[index, "signal_exact_match"] = (
                "True" if all_correct else "False"
            )

            predictions.at[index, "model_status"] = "classified"
            predictions.at[index, "latency_seconds"] = str(
                round(latency, 4)
            )
            predictions.at[index, "error"] = ""

            print(
                f"Completed {ticket_id} | "
                f"exact match={all_correct} | "
                f"latency={latency:.2f}s"
            )

        except Exception as exc:
            latency = time.perf_counter() - start

            predictions.at[index, "model_status"] = "error"
            predictions.at[index, "latency_seconds"] = str(
                round(latency, 4)
            )
            predictions.at[index, "error"] = str(exc)

            print(f"ERROR {ticket_id}: {exc}")

        # Save after every ticket, including failed attempts.
        save_predictions(predictions)

        if index < total - 1:
            time.sleep(GEMINI_DELAY_SECONDS)

    return predictions


def generate_metrics(predictions):
    successful = predictions[
        predictions["model_status"] == "classified"
    ].copy()

    failed = predictions[
        predictions["model_status"] != "classified"
    ].copy()

    if successful.empty:
        print("\nNo successful Gemini predictions.")
        print("Metrics cannot be calculated.")
        print("Review:", PREDICTIONS_PATH)
        return

    metric_rows = []
    report_rows = []

    for field in SIGNAL_FIELDS:
        actual = successful[f"expected_{field}"].astype(str)
        predicted = successful[f"predicted_{field}"].astype(str)

        labels = sorted(ALLOWED_VALUES[field])

        precision, recall, f1, _ = precision_recall_fscore_support(
            actual,
            predicted,
            labels=labels,
            average="macro",
            zero_division=0,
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
            actual,
            predicted,
            labels=labels,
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

        CONFUSION_DIR.mkdir(parents=True, exist_ok=True)

        matrix = confusion_matrix(
            actual,
            predicted,
            labels=labels,
        )

        matrix_df = pd.DataFrame(
            matrix,
            index=labels,
            columns=labels,
        )

        matrix_df.index.name = "expected"

        matrix_df.to_csv(
            CONFUSION_DIR / f"{field}_confusion_matrix.csv"
        )

    metrics = pd.DataFrame(metric_rows)
    metrics.to_csv(METRICS_PATH, index=False)

    pd.DataFrame(report_rows).to_csv(
        REPORT_PATH,
        index=False,
    )

    # Calculate exact matches directly from the five signal fields.
    exact_match_count = 0
    total_correct = 0

    for _, result in successful.iterrows():
        ticket_correct = 0

        for field in SIGNAL_FIELDS:
            is_correct = (
                str(result[f"expected_{field}"])
                == str(result[f"predicted_{field}"])
            )

            if is_correct:
                ticket_correct += 1
                total_correct += 1

        if ticket_correct == len(SIGNAL_FIELDS):
            exact_match_count += 1

    avg_latency = pd.to_numeric(
        successful["latency_seconds"],
        errors="coerce",
    ).mean()

    total_fields = len(successful) * len(SIGNAL_FIELDS)

    print("\nFINAL GEMINI PRIORITY-SIGNAL EVALUATION")
    print("=" * 55)

    print(f"Dataset tickets: {len(predictions)}")
    print(f"Successful extractions: {len(successful)}")
    print(f"Failed/pending extractions: {len(failed)}")

    print(
        f"Five-signal exact matches: "
        f"{exact_match_count}/{len(successful)}"
    )

    print(
        f"Signal-field agreement: "
        f"{total_correct}/{total_fields} "
        f"({total_correct / total_fields:.2%})"
    )

    print(
        f"Average extraction latency: {avg_latency:.3f} seconds"
    )

    print("\nPer-signal metrics:")
    print(metrics.to_string(index=False))

    if not failed.empty:
        print("\nFailed/pending tickets:")
        print(
            failed[["ticket_id", "model_status", "error"]]
            .to_string(index=False)
        )

    print("\nSaved predictions:", PREDICTIONS_PATH)
    print("Saved metrics:", METRICS_PATH)
    print("Saved classification report:", REPORT_PATH)
    print("Saved confusion matrices:", CONFUSION_DIR)


def main():
    df = load_dataset()
    predictions = load_predictions(df)

    print(f"\nLoaded {len(df)} final annotated tickets.")
    print("Using the finalized expected signal labels.")
    print("Gemini uses the production signal extraction function.")
    print("Production prompt and priority engine are unchanged.")

    predictions = evaluate_tickets(df, predictions)
    generate_metrics(predictions)


if __name__ == "__main__":
    main()
