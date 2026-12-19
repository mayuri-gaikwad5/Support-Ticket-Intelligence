
import json
import shutil
import time
from pathlib import Path

import pandas as pd

from ai_engine.classification.gemini_classifier import (
    classify_ticket_with_gemini,
)


ROOT = Path(__file__).resolve().parents[3]
DATASET = ROOT / "data" / "evaluation" / "classification_evaluation.csv"
OUTPUT_DIR = ROOT / "data" / "evaluation" / "classification_results"

PREDICTIONS_FILE = OUTPUT_DIR / "gemini_predictions.csv"
BACKUP_FILE = OUTPUT_DIR / "gemini_predictions_before_retry.csv"

GEMINI_DELAY_SECONDS = 6.2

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


def main():
    if not DATASET.exists():
        raise FileNotFoundError(f"Dataset not found: {DATASET}")

    if not PREDICTIONS_FILE.exists():
        raise FileNotFoundError(
            f"Gemini predictions not found: {PREDICTIONS_FILE}"
        )

    dataset = pd.read_csv(DATASET)
    results = pd.read_csv(PREDICTIONS_FILE)

    if len(dataset) != len(results):
        raise ValueError("Dataset and Gemini prediction row counts differ.")

    if not dataset["ticket_id"].equals(results["ticket_id"]):
        raise ValueError("Dataset and prediction ticket IDs do not match.")

    failed_rows = results.index[
        results["model_status"].eq("error")
    ].tolist()

    if not failed_rows:
        print("No failed Gemini predictions found. Nothing to retry.")
        return

    # Preserve the original full-run output.
    if not BACKUP_FILE.exists():
        shutil.copy2(PREDICTIONS_FILE, BACKUP_FILE)
        print(f"Original results backed up to: {BACKUP_FILE}")
    else:
        print(f"Existing backup preserved: {BACKUP_FILE}")

    print(f"\nFailed predictions to retry: {len(failed_rows)}")

    for attempt_number, result_index in enumerate(failed_rows, start=1):
        row = dataset.iloc[result_index]
        ticket_id = row["ticket_id"]
        ticket_text = f"{row['title']}. {row['description']}"

        print(
            f"\nRetry {attempt_number}/{len(failed_rows)}: {ticket_id}"
        )

        try:
            response = classify_ticket_with_gemini(ticket_text)

            primary = response.get("primary_category")
            secondary = response.get("secondary_categories", []) or []
            issues = response.get("identified_issues", []) or []
            reason = response.get("reason")
            status = response.get("status")

            if primary not in LABELS:
                raise ValueError(
                    f"Invalid Gemini primary category: {primary}"
                )

            if not isinstance(secondary, list):
                raise ValueError("Secondary categories must be a list.")

            if any(category not in LABELS for category in secondary):
                raise ValueError(
                    "Gemini returned an invalid secondary category."
                )

            if not isinstance(issues, list):
                raise ValueError("Identified issues must be a list.")

            expected = row["expected_category"]
            primary_correct = primary == expected
            category_identified = (
                primary == expected or expected in secondary
            )

            results.at[result_index, "predicted_category"] = primary
            results.at[result_index, "secondary_categories"] = json.dumps(
                secondary,
                ensure_ascii=False,
            )
            results.at[result_index, "identified_issues"] = json.dumps(
                issues,
                ensure_ascii=False,
            )
            results.at[result_index, "reason"] = reason
            results.at[result_index, "primary_correct"] = primary_correct
            results.at[result_index, "category_identified"] = (
                category_identified
            )
            results.at[result_index, "model_status"] = status
            results.at[result_index, "error"] = None

            print(
                f"Success | Primary={primary} | "
                f"Secondary={secondary} | "
                f"Primary Correct={primary_correct}"
            )

        except Exception as exc:
            results.at[result_index, "predicted_category"] = None
            results.at[result_index, "secondary_categories"] = "[]"
            results.at[result_index, "identified_issues"] = "[]"
            results.at[result_index, "reason"] = None
            results.at[result_index, "primary_correct"] = False
            results.at[result_index, "category_identified"] = False
            results.at[result_index, "model_status"] = "error"
            results.at[result_index, "error"] = str(exc)

            print(f"Retry failed: {exc}")

        if attempt_number < len(failed_rows):
            time.sleep(GEMINI_DELAY_SECONDS)

    # Recalculate final metrics using all original rows plus retries.
    actual = dataset["expected_category"].tolist()
    predicted = results["predicted_category"].tolist()

    valid_predictions = [
        value if value in LABELS else "__INVALID__"
        for value in predicted
    ]

    from sklearn.metrics import accuracy_score, f1_score

    accuracy = accuracy_score(actual, valid_predictions)
    macro_f1 = f1_score(
        actual,
        valid_predictions,
        labels=LABELS,
        average="macro",
        zero_division=0,
    )

    primary_correct = int(
        (results["primary_correct"] == True).sum()
    )
    identified = int(
        (results["category_identified"] == True).sum()
    )
    secondary_only = int(
        (
            (results["category_identified"] == True)
            & (results["primary_correct"] == False)
        ).sum()
    )

    results.to_csv(PREDICTIONS_FILE, index=False)

    # Rebuild model comparison using the saved BART results.
    bart_file = OUTPUT_DIR / "bart_predictions.csv"

    if not bart_file.exists():
        raise FileNotFoundError(f"BART predictions not found: {bart_file}")

    bart_results = pd.read_csv(bart_file)

    if not dataset["ticket_id"].equals(bart_results["ticket_id"]):
        raise ValueError("BART prediction ticket IDs do not match.")

    comparison = pd.DataFrame({
        "ticket_id": dataset["ticket_id"],
        "expected_category": dataset["expected_category"],
        "bart_prediction": bart_results["predicted_category"],
        "gemini_primary_prediction": results["predicted_category"],
        "gemini_secondary_categories": results["secondary_categories"],
        "gemini_primary_correct": results["primary_correct"],
        "gemini_category_identified": results["category_identified"],
    })

    comparison["models_agree"] = (
        comparison["bart_prediction"]
        == comparison["gemini_primary_prediction"]
    )

    comparison.to_csv(
        OUTPUT_DIR / "model_comparison.csv",
        index=False,
    )

    # Preserve BART metrics and update Gemini metrics.
    from ai_engine.classification.evaluation.evaluate_classification_metrics import (
        evaluate_existing_bart,
    )

    bart_metrics, _ = evaluate_existing_bart(bart_results)

    gemini_metrics = {
        "model": "Gemini",
        "total_tickets": len(results),
        "primary_correct_predictions": primary_correct,
        "primary_accuracy": round(accuracy, 4),
        "primary_macro_f1": round(macro_f1, 4),
        "category_identified_predictions": identified,
        "category_identification_accuracy": round(
            identified / len(results), 4
        ),
        "secondary_only_correct": secondary_only,
        "average_latency_seconds": round(
            results["latency_seconds"].mean(), 4
        ),
        "out_of_scope_predictions": int(
            (results["model_status"] == "out_of_scope").sum()
        ),
        "errors": int(results["error"].notna().sum()),
    }

    pd.DataFrame([bart_metrics, gemini_metrics]).to_csv(
        OUTPUT_DIR / "classification_metrics.csv",
        index=False,
    )

    print("\nFINAL GEMINI RESULTS AFTER RETRY")
    print(f"Total tickets: {len(results)}")
    print(f"Primary correct: {primary_correct}")
    print(f"Primary accuracy: {accuracy:.4f}")
    print(f"Primary macro F1: {macro_f1:.4f}")
    print(f"Category identified: {identified}")
    print(f"Category identification accuracy: {identified / len(results):.4f}")
    print(f"Secondary-only correct: {secondary_only}")
    print(f"Remaining errors: {int(results['error'].notna().sum())}")

    print("\nUpdated files:")
    print(PREDICTIONS_FILE)
    print(OUTPUT_DIR / "model_comparison.csv")
    print(OUTPUT_DIR / "classification_metrics.csv")


if __name__ == "__main__":
    main()
