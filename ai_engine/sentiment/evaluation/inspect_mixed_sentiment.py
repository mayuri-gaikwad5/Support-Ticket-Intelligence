"""
Diagnostic experiment for mixed-sentiment support tickets.

This script does not change the production sentiment pipeline and does not
claim an accuracy score. It splits contrastive clauses for inspection, then
runs both pretrained models on each clause so we can see whether a model
recognises different emotional signals within one ticket.
"""

import re

from ai_engine.sentiment.evaluation.cardiff_sentiment import (
    analyze_sentiment as analyze_cardiff,
)
from ai_engine.sentiment.models.horizon_sentiment import (
    analyze_sentiment as analyze_horizon,
)


MIXED_TICKETS = [
    {
        "id": 1,
        "text": "The application is excellent, but the login process is frustrating and keeps failing.",
    },
    {
        "id": 2,
        "text": "Thank you for resolving my issue. However, I am disappointed that it took three days.",
    },
    {
        "id": 3,
        "text": "I like the new dashboard. It looks clean, works smoothly, and is easy to use.",
    },
    {
        "id": 4,
        "text": "The support team was helpful, but I am still unable to access my account.",
    },
    {
        "id": 5,
        "text": "The application is working fine, although the latest update could be better.",
    },
    {
        "id": 6,
        "text": "I am very happy with the service, even though the response was slightly delayed.",
    },
    {
        "id": 7,
        "text": "I expected better performance. The application is useful, but these repeated crashes are unacceptable.",
    },
    {
        "id": 8,
        "text": "The feature is interesting. I am not sure whether I like the new design yet.",
    },
    {
        "id": 9,
        "text": "I appreciate your assistance, and everything is finally working perfectly!",
    },
    {
        "id": 10,
        "text": "The payment was successful, but the order is missing. I am relieved that the money was not lost, but this is still worrying.",
    },
]


# Split only on explicit contrast markers. This is an inspection heuristic,
# not a linguistic parser and not a production classification rule.
CONTRAST_PATTERN = re.compile(
    r"\s+(?:(?:but|however|although|though|yet|whereas)\s+)",
    flags=re.IGNORECASE,
)


def split_contrastive_clauses(text: str) -> list[str]:
    clauses = []

    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        parts = CONTRAST_PATTERN.split(sentence)

        for part in parts:
            clause = part.strip(" ,;:.!?")
            if clause:
                clauses.append(clause)

    return clauses


def print_model_result(model_name: str, analyzer, clauses: list[str]) -> None:
    print(f"  {model_name}")

    for index, clause in enumerate(clauses, start=1):
        result = analyzer(clause)
        print(
            f"    Clause {index}: {clause}\n"
            f"      Prediction: {result['sentiment']} "
            f"(score={result['score']:.4f})"
        )


def main() -> None:
    print("MIXED-SENTIMENT CLAUSE INSPECTION")
    print("Diagnostic only: no ground-truth metrics are calculated.")
    print("=" * 88)

    for ticket in MIXED_TICKETS:
        clauses = split_contrastive_clauses(ticket["text"])

        print(f"\nTicket {ticket['id']}: {ticket['text']}")
        print(f"Extracted clauses: {len(clauses)}")

        print_model_result("Horizon Labs", analyze_horizon, clauses)
        print_model_result("CardiffNLP", analyze_cardiff, clauses)

        print("-" * 88)


if __name__ == "__main__":
    main()
