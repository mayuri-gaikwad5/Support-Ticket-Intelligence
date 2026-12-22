import pytest

from ai_engine.sentiment.evaluation.inspect_spacy_clause_sentiment import (
    aggregate_clause_sentiment,
)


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
