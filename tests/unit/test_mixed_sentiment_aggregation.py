import pytest

from ai_engine.sentiment.evaluation.inspect_spacy_clause_sentiment import (
    aggregate_clause_sentiment,
)
from ai_engine.sentiment.clause_sentiment import get_sentiment_breakdown



@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        (["Positive", "Positive"], "Positive"),
        (["Negative", "Negative"], "Negative"),
        (["Neutral", "Neutral"], "Neutral"),
        (["Positive", "Negative"], "Mixed"),
        (["Positive", "Neutral"], "Mixed"),
        (["Negative", "Neutral"], "Mixed"),
        (["Positive", "Negative", "Neutral"], "Mixed"),
    ],
)
def test_clause_sentiment_combinations(labels, expected):
    assert aggregate_clause_sentiment(labels, "Neutral") == expected


def test_no_extracted_clauses_uses_whole_ticket_prediction():
    assert aggregate_clause_sentiment([], "Negative") == "Negative"


@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        (["Positive", "Positive"], ["Positive"]),
        (["Positive", "Negative"], ["Positive", "Negative"]),
        (["Positive", "Neutral"], ["Positive", "Neutral"]),
        (["Negative", "Neutral"], ["Negative", "Neutral"]),
        (["Positive", "Negative", "Neutral"], ["Positive", "Negative", "Neutral"]),
        (["Negative", "Positive", "Negative"], ["Negative", "Positive"]),
    ],
)
def test_sentiment_breakdown_preserves_distinct_labels_in_first_seen_order(labels, expected):
    assert get_sentiment_breakdown(labels, "Neutral") == expected


def test_sentiment_breakdown_uses_whole_ticket_fallback_when_no_clauses_exist():
    assert get_sentiment_breakdown([], "Negative") == ["Negative"]
