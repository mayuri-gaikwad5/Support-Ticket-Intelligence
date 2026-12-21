from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from ai_engine.priority.priority_engine import determine_priority


ROOT = Path(__file__).resolve().parents[3]
DATASET = ROOT / "data" / "evaluation" / "priority_results" / "curated_priority_evaluation.csv"
OUTPUT = ROOT / "data" / "evaluation" / "priority_results" / "curated_rule_validation_results.csv"
LABELS = ["Low", "Medium", "High", "Critical", "Review"]
SIGNALS = ["security", "scope", "severity", "business_impact", "workaround"]


def main():
    df = pd.read_csv(DATASET, keep_default_na=False)
    required = ["ticket_id", "description", "expected_priority", "expected_category"]
    required += [f"expected_{field}" for field in SIGNALS]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
    if df["ticket_id"].duplicated().any():
        raise ValueError("Duplicate ticket IDs found.")
    if set(df["expected_priority"]) != set(LABELS):
        raise ValueError("Dataset must contain all five priority labels.")

    records = []
    for _, row in df.iterrows():
        signals = {field: row[f"expected_{field}"] for field in SIGNALS}
        result = determine_priority(signals, row["expected_category"])
        predicted = result["priority"] or "Review"
        records.append({
            "ticket_id": row["ticket_id"],
            "title": row["title"],
            "expected_priority": row["expected_priority"],
            "predicted_priority": predicted,
            "status": result["status"],
            "rule_fired": result["rule_fired"],
            "correct": predicted == row["expected_priority"],
            "reason": result["reason"],
        })

    output = pd.DataFrame(records)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(OUTPUT, index=False)

    print("\nCURATED PRIORITY RULE VALIDATION")
    print("=" * 48)
    print(f"Scenarios: {len(output)}")
    print(f"Correct: {int(output['correct'].sum())}")
    print(f"Incorrect: {int((~output['correct']).sum())}")
    print(f"Accuracy: {accuracy_score(output['expected_priority'], output['predicted_priority']):.3f}")
    print("\nExpected class support:")
    print(df["expected_priority"].value_counts().reindex(LABELS, fill_value=0).to_string())
    print("\nClassification report:")
    print(classification_report(
        output["expected_priority"], output["predicted_priority"],
        labels=LABELS, zero_division=0
    ))
    print("Confusion matrix (rows=expected, columns=predicted):")
    print(pd.DataFrame(
        confusion_matrix(output["expected_priority"], output["predicted_priority"], labels=LABELS),
        index=LABELS, columns=LABELS
    ).to_string())
    print("\nMismatches:")
    mismatches = output.loc[~output["correct"], [
        "ticket_id", "title", "expected_priority", "predicted_priority", "rule_fired"
    ]]
    print(mismatches.to_string(index=False) if not mismatches.empty else "None")
    print(f"\nDetailed results saved to: {OUTPUT}")


if __name__ == "__main__":
    main()
