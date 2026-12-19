
import time
from pathlib import Path

import pandas as pd

from ai_engine.priority.gemini_extractor import extract_impact_signals


ROOT = Path(__file__).resolve().parents[3]
DATASET = ROOT / "data/evaluation/classification_evaluation.csv"
RESULTS = ROOT / "data/evaluation/priority_results/gemini_priority_signal_predictions.csv"

SIGNALS = [
    "security",
    "scope",
    "severity",
    "business_impact",
    "workaround",
]

DELAY_SECONDS = 6.2


def main():
    dataset = pd.read_csv(DATASET)
    results = pd.read_csv(RESULTS)

    failed = results.index[results["model_status"] == "error"].tolist()

    print(f"Failed tickets to retry: {len(failed)}")

    if not failed:
        print("No failed tickets. Nothing to retry.")
        return

    descriptions = dataset.set_index("ticket_id")["description"]

    for count, index in enumerate(failed, start=1):
        ticket_id = results.at[index, "ticket_id"]

        print(f"\n[{count}/{len(failed)}] Retrying {ticket_id}...")

        start = time.perf_counter()

        try:
            description = descriptions.loc[ticket_id]
            prediction = extract_impact_signals(description)

            for signal in SIGNALS:
                predicted = prediction[signal]
                expected = results.at[index, f"expected_{signal}"]

                results.at[index, f"predicted_{signal}"] = predicted
                results.at[index, f"correct_{signal}"] = (
                    str(predicted) == str(expected)
                )

            results.at[index, "signal_exact_match"] = all(
                bool(results.at[index, f"correct_{signal}"])
                for signal in SIGNALS
            )

            results.at[index, "model_status"] = "classified"
            results.at[index, "error"] = None

            print(f"Successful: {ticket_id}")

        except Exception as exc:
            results.at[index, "error"] = str(exc)
            print(f"Retry failed: {ticket_id} | {exc}")

        results.at[index, "latency_seconds"] = round(
            time.perf_counter() - start, 4
        )

        results.to_csv(RESULTS, index=False)

        if count < len(failed):
            time.sleep(DELAY_SECONDS)

    print("\nRETRY SUMMARY")
    print("=" * 40)
    print(results["model_status"].value_counts(dropna=False))
    print(f"\nUpdated results: {RESULTS}")


if __name__ == "__main__":
    main()
