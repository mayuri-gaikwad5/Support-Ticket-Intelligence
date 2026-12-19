
from collections import Counter

from ai_engine.sentiment.evaluation.test_sentiment_samples import test_tickets
from ai_engine.sentiment.evaluation.cardiff_sentiment import (
    analyze_sentiment as analyze_cardiff,
)
from ai_engine.sentiment.models.horizon_sentiment import (
    analyze_sentiment as analyze_horizon,
)


LABELS = ["Negative", "Neutral", "Positive"]


def evaluate_model(model_name, analyzer):
    actual = []
    predicted = []

    print(f"\nEvaluating {model_name}...")

    for ticket in test_tickets:
        result = analyzer(ticket["text"])
        actual.append(ticket["expected"])
        predicted.append(result["sentiment"])

    total = len(actual)
    correct = sum(a == p for a, p in zip(actual, predicted))

    print(f"\n{'=' * 55}")
    print(model_name)
    print(f"{'=' * 55}")
    print(f"Total samples: {total}")
    print(f"Correct predictions: {correct}")
    print(f"Accuracy: {correct / total:.4f}")

    macro_f1 = 0.0

    print("\nPer-class metrics:")

    for label in LABELS:
        tp = sum(
            a == label and p == label
            for a, p in zip(actual, predicted)
        )
        fp = sum(
            a != label and p == label
            for a, p in zip(actual, predicted)
        )
        fn = sum(
            a == label and p != label
            for a, p in zip(actual, predicted)
        )

        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0.0
        )

        macro_f1 += f1

        print(
            f"{label}: "
            f"Precision={precision:.4f}, "
            f"Recall={recall:.4f}, "
            f"F1={f1:.4f}"
        )

    macro_f1 /= len(LABELS)
    print(f"\nMacro F1: {macro_f1:.4f}")

    print("\nConfusion matrix:")
    print("Rows = Actual | Columns = Predicted")
    print(f"{'Actual':<12}" + "".join(f"{label:<12}" for label in LABELS))

    for actual_label in LABELS:
        row = [
            sum(
                a == actual_label and p == predicted_label
                for a, p in zip(actual, predicted)
            )
            for predicted_label in LABELS
        ]

        print(f"{actual_label:<12}" + "".join(f"{value:<12}" for value in row))

    mismatches = [
        (ticket["id"], ticket["expected"], prediction)
        for ticket, prediction in zip(test_tickets, predicted)
        if ticket["expected"] != prediction
    ]

    print("\nIncorrect predictions:")
    if mismatches:
        for ticket_id, expected, prediction in mismatches:
            print(
                f"Ticket {ticket_id}: "
                f"Expected={expected}, Predicted={prediction}"
            )
    else:
        print("None")

    return {
        "accuracy": correct / total,
        "macro_f1": macro_f1,
    }


if __name__ == "__main__":
    print("SENTIMENT MODEL EVALUATION")
    print(f"Dataset size: {len(test_tickets)}")

    evaluate_model("CardiffNLP", analyze_cardiff)
    evaluate_model("Horizon Labs", analyze_horizon)
