
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
)

from ai_engine.priority.priority_engine import determine_priority


ROOT = Path(__file__).resolve().parents[3]
RESULT_DIR = ROOT / "data/evaluation/priority_results"

INPUT_FILE = RESULT_DIR / "final_priority_predictions.csv"
OUTPUT_FILE = RESULT_DIR / "priority_experiment_predictions.csv"
METRICS_FILE = RESULT_DIR / "priority_experiment_metrics.csv"
MATRIX_FILE = RESULT_DIR / "priority_experiment_confusion_matrix.csv"

LABELS = ["Low", "Medium", "High", "Critical", "Review"]


def experimental_priority(signals, category):
    # First apply the unchanged production priority rules.
    result = determine_priority(
        signals=signals,
        category=category,
    )

    # Experimental fallback: degraded functional issue,
    # but affected-user scope is not established.
    if (
        result["status"] == "Review"
        and signals["scope"] == "Unknown"
        and signals["severity"] == "Degraded"
        and signals["business_impact"]
        in {"Unknown", "Non-critical", "None"}
    ):
        return {
            "priority": "Medium",
            "status": "Assigned",
            "reason": (
                "A degraded functional issue is reported, "
                "but affected-user scope is unknown."
            ),
            "rule_fired": "experimental_unknown_scope_degraded",
        }

    return result


def calculate_metrics(y_true, y_pred, model_name):
    precision, recall, f1, support = (
        precision_recall_fscore_support(
            y_true,
            y_pred,
            labels=LABELS,
            zero_division=0,
        )
    )

    rows = []

    for i, label in enumerate(LABELS):
        rows.append({
            "evaluation": model_name,
            "priority": label,
            "precision": precision[i],
            "recall": recall[i],
            "f1_score": f1[i],
            "support": support[i],
        })

    macro = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=LABELS,
        average="macro",
        zero_division=0,
    )

    return rows, {
        "evaluation": model_name,
        "accuracy": accuracy_score(y_true, y_pred),
        "macro_precision": macro[0],
        "macro_recall": macro[1],
        "macro_f1": macro[2],
    }


def main():
    df = pd.read_csv(INPUT_FILE)

    if len(df) != 120:
        raise ValueError(
            f"Expected 120 tickets, found {len(df)}"
        )

    required = [
        "ticket_id",
        "expected_priority",
        "predicted_priority",
        "predicted_category",
        "security",
        "scope",
        "severity",
        "business_impact",
        "workaround",
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    experimental_results = []

    for _, row in df.iterrows():
        signals = {
            "security": row["security"],
            "scope": row["scope"],
            "severity": row["severity"],
            "business_impact": row["business_impact"],
            "workaround": row["workaround"],
        }

        result = experimental_priority(
            signals,
            row["predicted_category"],
        )

        experimental_results.append({
            "experimental_priority": (
                result["priority"] or "Review"
            ),
            "experimental_rule_fired": result["rule_fired"],
            "experimental_status": result["status"],
        })

    experiment = pd.DataFrame(experimental_results)
    output = pd.concat(
        [df.reset_index(drop=True), experiment],
        axis=1,
    )

    output["baseline_correct"] = (
        output["predicted_priority"]
        == output["expected_priority"]
    )

    output["experiment_correct"] = (
        output["experimental_priority"]
        == output["expected_priority"]
    )

    output["priority_changed"] = (
        output["predicted_priority"]
        != output["experimental_priority"]
    )

    y_true = output["expected_priority"]

    baseline_rows, baseline_summary = calculate_metrics(
        y_true,
        output["predicted_priority"],
        "Production baseline",
    )

    experiment_rows, experiment_summary = calculate_metrics(
        y_true,
        output["experimental_priority"],
        "Experimental rules",
    )

    metrics = pd.DataFrame(
        baseline_rows + experiment_rows
    )

    summaries = pd.DataFrame([
        baseline_summary,
        experiment_summary,
    ])

    baseline_matrix = confusion_matrix(
        y_true,
        output["predicted_priority"],
        labels=LABELS,
    )

    experiment_matrix = confusion_matrix(
        y_true,
        output["experimental_priority"],
        labels=LABELS,
    )

    matrix = pd.concat(
        [
            pd.DataFrame(
                baseline_matrix,
                index=[f"baseline_actual_{x}" for x in LABELS],
                columns=[f"baseline_predicted_{x}" for x in LABELS],
            ),
            pd.DataFrame(
                experiment_matrix,
                index=[f"experiment_actual_{x}" for x in LABELS],
                columns=[f"experiment_predicted_{x}" for x in LABELS],
            ),
        ],
        axis=1,
    )

    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    output.to_csv(OUTPUT_FILE, index=False)
    metrics.to_csv(METRICS_FILE, index=False)
    matrix.to_csv(MATRIX_FILE)

    print("\nPRIORITY RULE EXPERIMENT")
    print("=" * 55)

    print("\nOverall comparison:")
    print(summaries.to_string(index=False))

    print("\nPer-priority metrics:")
    print(metrics.to_string(index=False))

    print("\nPrediction changes:")
    print(
        f"Changed predictions: "
        f"{int(output['priority_changed'].sum())}"
    )

    print(
        f"Baseline correct: "
        f"{int(output['baseline_correct'].sum())}/120"
    )

    print(
        f"Experiment correct: "
        f"{int(output['experiment_correct'].sum())}/120"
    )

    print(
        f"Newly corrected: "
        f"{int((~output['baseline_correct'] & output['experiment_correct']).sum())}"
    )

    print(
        f"Previously correct but now incorrect: "
        f"{int((output['baseline_correct'] & ~output['experiment_correct']).sum())}"
    )

    print("\nExperimental rule usage:")
    print(
        output["experimental_rule_fired"]
        .value_counts()
        .to_string()
    )

    print("\nSaved files:")
    print(OUTPUT_FILE)
    print(METRICS_FILE)
    print(MATRIX_FILE)


if __name__ == "__main__":
    main()
