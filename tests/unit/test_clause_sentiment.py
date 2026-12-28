import pytest

from ai_engine.sentiment import clause_sentiment as sentiment


class FakeParser:
    def __init__(self, clauses):
        self.clauses = clauses

    def __call__(self, text):
        return self


def test_analyze_ticket_sentiment_returns_positive_when_all_clauses_agree(monkeypatch):
    monkeypatch.setattr(sentiment, "analyze_horizon_sentiment", lambda text: {
        "sentiment": "Positive", "score": 0.99, "model": "Horizon"
    })
    monkeypatch.setattr(sentiment, "_load_parser", lambda: FakeParser([
        {"sentence": 1, "dependency": "ROOT", "text": "First positive clause"},
        {"sentence": 2, "dependency": "ROOT", "text": "Second positive clause"},
    ]))
    monkeypatch.setattr(sentiment, "extract_clauses", lambda doc: doc.clauses)

    result = sentiment.analyze_ticket_sentiment("A positive ticket description.")

    assert result["sentiment"] == "Positive"
    assert result["is_mixed_sentiment"] is False
    assert result["sentiment_breakdown"] == ["Positive"]
    assert len(result["clause_sentiments"]) == 2


def test_analyze_ticket_sentiment_returns_mixed_for_different_clause_labels(monkeypatch):
    predictions = {
        "A useful application": ("Positive", 0.90),
        "Repeated crashes are frustrating": ("Negative", 0.96),
    }

    def fake_horizon(text):
        label, score = predictions.get(text, ("Neutral", 0.93))
        return {"sentiment": label, "score": score, "model": "Horizon"}

    monkeypatch.setattr(sentiment, "analyze_horizon_sentiment", fake_horizon)
    monkeypatch.setattr(sentiment, "_load_parser", lambda: FakeParser([
        {"sentence": 1, "dependency": "ROOT", "text": "A useful application"},
        {"sentence": 1, "dependency": "conj", "text": "Repeated crashes are frustrating"},
    ]))
    monkeypatch.setattr(sentiment, "extract_clauses", lambda doc: doc.clauses)

    result = sentiment.analyze_ticket_sentiment(
        "The application is useful, but repeated crashes are frustrating."
    )

    assert result["overall_sentiment"] == "Neutral"
    assert result["sentiment"] == "Mixed"
    assert result["is_mixed_sentiment"] is True
    assert result["sentiment_breakdown"] == ["Positive", "Negative"]
    assert [item["sentiment"] for item in result["clause_sentiments"]] == [
        "Positive", "Negative"
    ]


def test_analyze_ticket_sentiment_falls_back_to_whole_ticket_when_no_clauses(monkeypatch):
    monkeypatch.setattr(sentiment, "analyze_horizon_sentiment", lambda text: {
        "sentiment": "Neutral", "score": 0.98, "model": "Horizon"
    })
    monkeypatch.setattr(sentiment, "_load_parser", lambda: FakeParser([]))
    monkeypatch.setattr(sentiment, "extract_clauses", lambda doc: [])

    result = sentiment.analyze_ticket_sentiment("A neutral ticket description.")

    assert result["sentiment"] == "Neutral"
    assert result["is_mixed_sentiment"] is False
    assert result["sentiment_breakdown"] == ["Neutral"]
    assert result["clause_sentiments"] == []


@pytest.mark.parametrize("invalid_text", ["", "   ", None, 123])
def test_analyze_ticket_sentiment_rejects_invalid_text(invalid_text):
    with pytest.raises(ValueError, match="Ticket text cannot be empty"):
        sentiment.analyze_ticket_sentiment(invalid_text)
