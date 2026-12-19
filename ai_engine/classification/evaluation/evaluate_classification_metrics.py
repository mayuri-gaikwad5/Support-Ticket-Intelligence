
import json
import time
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

from ai_engine.classification.category_classifier import classify_ticket
from ai_engine.classification.gemini_classifier import (
    classify_ticket_with_gemini,
)


ROOT = Path(__file__).resolve().parents[3]
DATASET = ROOT / "data" / "evaluation" / "classification_evaluation.csv"
OUTPUT_DIR = ROOT / "data" / "evaluation" / "classification_results"

LABELS = [
    "Technical Issue",
    "Payment / Billing",
    "Account / Authentication",
    "Application Performance",
    "Data / Reporting Issue",
    "General Inquiry",
    "Feature Request",
    "Other",
]

# Gemini free-tier quota protection.
GEMINI_DELAY_SECONDS = 6.2


def calculate_primary_metrics(actual, predicted):
    """Calculate standard single-label classification metrics."""

    valid_predictions = [
        prediction if prediction in LABELS else "__INVALID__"
        for prediction in predicted
    ]

    correct = sum(
        expected == prediction
        for expected, prediction in zip(actual, predicted)
    )

    accuracy = correct / len(actual)

    macro_f1 = f1_score(
        actual,
        valid_predictions,
        labels=LABELS,
        average="macro",
        zero_division=0,
    )

    print(f"Primary accuracy: {accuracy:.4f}")
    print(f"Primary macro F1: {macro_f1:.4f}")

    print("\nPrimary classification report:")
    print(
        classification_report(
            actual,
            valid_predictions,
            labels=LABELS,
            zero_division=0,
        )
    )

    print("\nPrimary confusion matrix:")
    print(confusion_matrix(actual, valid_predictions, labels=LABELS))

    return correct, accuracy, macro_f1


def evaluate_model(name, analyzer, df):
    actual = []
    predicted = []
    records = []

    print(f"\nEvaluating {name}...")

    for index, row in enumerate(df.itertuples(), start=1):
        ticket_text = f"{row.title}. {row.description}"
        start = time.perf_counter()

        prediction = None
        secondary_categories = []
        identified_issues = []
        reason = None
        status = "error"
        error = None

        try:
            result = analyzer(ticket_text)

            if name == "BART":
                prediction = result.get("predicted_category")
                status = result.get("status")

            else:
                prediction = result.get("primary_category")
                secondary_categories = result.get(
                    "secondary_categories", []
                ) or []
                identified_issues = result.get(
                    "identified_issues", []
                ) or []
                reason = result.get("reason")
                status = result.get("status")

            if not isinstance(secondary_categories, list):
                secondary_categories = []

            if any(category not in LABELS for category in secondary_categories):
                raise ValueError(
                    "Gemini returned an invalid secondary category."
                )

            error = None

        except Exception as exc:
            prediction = None
            secondary_categories = []
            identified_issues = []
            reason = None
            status = "error"
            error = str(exc)

        elapsed = time.perf_counter() - start

        expected = row.expected_category

        # Primary-category evaluation.
        primary_correct = prediction == expected

        # Category identification evaluation:
        # expected category may appear as primary OR secondary.
        all_predicted_categories = set(secondary_categories)

        if prediction is not None:
            all_predicted_categories.add(prediction)

        category_identified = expected in all_predicted_categories

        actual.append(expected)
        predicted.append(prediction)

        records.append({
            "ticket_id": row.ticket_id,
            "expected_category": expected,
            "predicted_category": prediction,
            "secondary_categories": json.dumps(
                secondary_categories,
                ensure_ascii=False,
            ),
            "identified_issues": json.dumps(
                identified_issues,
                ensure_ascii=False,
            ),
            "reason": reason,
            "primary_correct": primary_correct,
            "category_identified": category_identified,
            "model_status": status,
            "latency_seconds": round(elapsed, 4),
            "error": error,
        })

        print(
            f"{row.ticket_id}: "
            f"Expected={expected} | "
            f"Primary={prediction} | "
            f"Secondary={secondary_categories} | "
            f"Primary Correct={primary_correct} | "
            f"Identified={category_identified} | "
            f"Status={status}"
        )

        # Respect Gemini free-tier request limits.
        if name == "Gemini" and index < len(df):
            time.sleep(GEMINI_DELAY_SECONDS)

    results = pd.DataFrame(records)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    results.to_csv(
        OUTPUT_DIR / f"{name.lower()}_predictions.csv",
        index=False,
    )

    correct, accuracy, macro_f1 = calculate_primary_metrics(
        actual, predicted
    )

    identified_count = int(results["category_identified"].sum())
    identification_accuracy = identified_count / len(results)

    primary_correct_count = int(results["primary_correct"].sum())

    print(f"\n{'=' * 55}")
    print(f"{name} EVALUATION SUMMARY")
    print(f"{'=' * 55}")
    print(f"Total tickets: {len(actual)}")
    print(f"Primary correct: {primary_correct_count}")
    print(f"Primary accuracy: {accuracy:.4f}")
    print(f"Category identified (primary OR secondary): {identified_count}")
    print(f"Category identification accuracy: {identification_accuracy:.4f}")

    if name == "Gemini":
        secondary_matches = int(
            (
                results["category_identified"]
                & ~results["primary_correct"]
            ).sum()
        )

        print(
            "Correctly identified through secondary category only:",
            secondary_matches,
        )

    metrics = {
        "model": name,
        "total_tickets": len(actual),
        "primary_correct_predictions": correct,
        "primary_accuracy": round(accuracy, 4),
        "primary_macro_f1": round(macro_f1, 4),
        "category_identified_predictions": identified_count,
        "category_identification_accuracy": round(
            identification_accuracy, 4
        ),
        "secondary_only_correct": (
            int(
                (
                    results["category_identified"]
                    & ~results["primary_correct"]
                ).sum()
            )
            if name == "Gemini"
            else 0
        ),
        "average_latency_seconds": round(
            results["latency_seconds"].mean(), 4
        ),
        "out_of_scope_predictions": int(
            (results["model_status"] == "out_of_scope").sum()
        ),
        "errors": int(results["error"].notna().sum()),
    }

    return metrics, results


def main():
    if not DATASET.exists():
        raise FileNotFoundError(f"Dataset not found: {DATASET}")

    df = pd.read_csv(DATASET)

    if df.empty:
        raise ValueError("Evaluation dataset is empty.")

    required_columns = {
        "ticket_id",
        "title",
        "description",
        "expected_category",
    }

    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Dataset is missing columns: {sorted(missing_columns)}"
        )

    if df["expected_category"].isna().any():
        raise ValueError("Expected category labels contain missing values.")

    if not df["expected_category"].isin(LABELS).all():
        raise ValueError("Dataset contains unknown expected categories.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("CLASSIFICATION MODEL EVALUATION")
    print(f"Dataset: {DATASET}")
    print(f"Total tickets: {len(df)}")

    # Preserve existing BART results when available.
    bart_file = OUTPUT_DIR / "bart_predictions.csv"

    if bart_file.exists():
        print("\nExisting BART results found. Reusing them.")
        bart_results = pd.read_csv(bart_file)

        if (
            len(bart_results) != len(df)
            or not bart_results["ticket_id"].equals(df["ticket_id"])
        ):
            raise ValueError(
                "Existing BART results do not match the current dataset. "
                "Review them before rerunning BART."
            )

        bart_metrics, _ = evaluate_existing_bart(bart_results)

    else:
        bart_metrics, bart_results = evaluate_model(
            "BART", classify_ticket, df
        )

    # Evaluate Gemini and capture both primary and secondary categories.
    gemini_metrics, gemini_results = evaluate_model(
        "Gemini", classify_ticket_with_gemini, df
    )

    comparison = pd.DataFrame({
        "ticket_id": df["ticket_id"],
        "expected_category": df["expected_category"],
        "bart_prediction": bart_results["predicted_category"],
        "gemini_primary_prediction": gemini_results["predicted_category"],
        "gemini_secondary_categories": gemini_results[
            "secondary_categories"
        ],
        "gemini_primary_correct": gemini_results["primary_correct"],
        "gemini_category_identified": gemini_results[
            "category_identified"
        ],
    })

    comparison["models_agree"] = (
        comparison["bart_prediction"]
        == comparison["gemini_primary_prediction"]
    )

    comparison.to_csv(
        OUTPUT_DIR / "model_comparison.csv",
        index=False,
    )

    metrics = pd.DataFrame([bart_metrics, gemini_metrics])

    metrics.to_csv(
        OUTPUT_DIR / "classification_metrics.csv",
        index=False,
    )

    print("\nFINAL MODEL COMPARISON")
    print(metrics.to_string(index=False))

    print(
        "\nBART/Gemini primary prediction agreement:",
        int(comparison["models_agree"].sum()),
        "/",
        len(comparison),
    )

    print("\nResults saved to:", OUTPUT_DIR)


def evaluate_existing_bart(results):
    """Calculate metrics from saved BART predictions without rerunning BART."""

    actual = results["expected_category"].tolist()
    predicted = results["predicted_category"].tolist()

    correct, accuracy, macro_f1 = calculate_primary_metrics(
        actual, predicted
    )

    metrics = {
        "model": "BART",
        "total_tickets": len(actual),
        "primary_correct_predictions": correct,
        "primary_accuracy": round(accuracy, 4),
        "primary_macro_f1": round(macro_f1, 4),
        "category_identified_predictions": correct,
        "category_identification_accuracy": round(accuracy, 4),
        "secondary_only_correct": 0,
        "average_latency_seconds": round(
            results["latency_seconds"].mean(), 4
        ),
        "out_of_scope_predictions": int(
            (results["model_status"] == "out_of_scope").sum()
        ),
        "errors": int(results["error"].notna().sum()),
    }

    return metrics, results


if __name__ == "__main__":
    main()
