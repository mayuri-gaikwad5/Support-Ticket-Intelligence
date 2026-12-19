
from pathlib import Path

import pandas as pd

from ai_engine.priority.priority_engine import determine_priority


ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data" / "evaluation"
RESULT_DIR = DATA_DIR / "priority_results"

CURRENT_FILE = DATA_DIR / "classification_evaluation.csv"
BACKUP_FILE = DATA_DIR / "classification_evaluation_backup.csv"
OUTPUT_FILE = RESULT_DIR / "expected_priority_validation.csv"

SIGNAL_COLUMNS = [
    "security",
    "scope",
    "severity",
    "business_impact",
    "workaround",
]

EXPECTED_COLUMNS = [f"expected_{name}" for name in SIGNAL_COLUMNS]


def main():
    current = pd.read_csv(CURRENT_FILE)
    backup = pd.read_csv(BACKUP_FILE)

    backup_priorities = backup[["ticket_id", "expected_priority"]].rename(
        columns={"expected_priority": "backup_priority"}
    )

    df = current.merge(backup_priorities, on="ticket_id", how="left")

    records = []

    for _, row in df.iterrows():
        signals = {
            name: row[f"expected_{name}"]
            for name in SIGNAL_COLUMNS
        }

        result = determine_priority(
            signals=signals,
            category=row["expected_category"],
        )

        calculated = result["priority"] or "Review"
        current_priority = row["expected_priority"]
        backup_priority = row["backup_priority"]

        records.append({
            "ticket_id": row["ticket_id"],
            "expected_category": row["expected_category"],
            **signals,
            "current_priority": current_priority,
            "backup_priority": backup_priority,
            "engine_priority": calculated,
            "engine_status": result["status"],
            "rule_fired": result["rule_fired"],
            "current_matches_engine": current_priority == calculated,
            "backup_matches_engine": backup_priority == calculated,
        })

    audit = pd.DataFrame(records)

    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    audit.to_csv(OUTPUT_FILE, index=False)

    print("\nPRIORITY LABEL VALIDATION")
    print("=" * 55)
    print(f"Total tickets: {len(audit)}")
    print(
        "Current labels matching engine:",
        int(audit["current_matches_engine"].sum()),
    )
    print(
        "Backup labels matching engine:",
        int(audit["backup_matches_engine"].sum()),
    )

    print("\nEngine priority distribution:")
    print(audit["engine_priority"].value_counts().to_string())

    print("\nCurrent label mismatches:")
    print(
        audit.loc[
            ~audit["current_matches_engine"],
            ["ticket_id", "current_priority", "engine_priority", "rule_fired"],
        ].to_string(index=False)
    )

    print("\nBackup label mismatches:")
    print(
        audit.loc[
            ~audit["backup_matches_engine"],
            ["ticket_id", "backup_priority", "engine_priority", "rule_fired"],
        ].to_string(index=False)
    )

    print(f"\nFull audit saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
