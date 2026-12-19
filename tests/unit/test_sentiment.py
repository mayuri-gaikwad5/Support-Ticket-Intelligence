
import pytest

from ai_engine.sentiment.models import horizon_sentiment as sentiment


class FakeClassifier:
    def __init__(self, label, score):
        self.label = label
        self.score = score
        self.received_text = None
        self.received_options = None

    def __call__(self, text, **kwargs):
        self.received_text = text
        self.received_options = kwargs

        return [{
            "label": self.label,
            "score": self.score,
        }]


def test_positive_sentiment(monkeypatch):
    fake = FakeClassifier("positive", 0.987654)

    monkeypatch.setattr(
        sentiment,
        "_load_classifier",
        lambda: fake,
    )

    result = sentiment.analyze_sentiment(
        "Thank you for resolving my issue."
    )

    assert result["sentiment"] == "Positive"
    assert result["score"] == 0.9877
    assert result["model"] == sentiment.MODEL_NAME


def test_negative_sentiment(monkeypatch):
    fake = FakeClassifier("negative", 0.923456)

    monkeypatch.setattr(
        sentiment,
        "_load_classifier",
        lambda: fake,
    )

    result = sentiment.analyze_sentiment(
        "I am extremely frustrated with this issue."
    )

    assert result["sentiment"] == "Negative"
    assert result["score"] == 0.9235


def test_neutral_sentiment(monkeypatch):
    fake = FakeClassifier("neutral", 0.876543)

    monkeypatch.setattr(
        sentiment,
        "_load_classifier",
        lambda: fake,
    )

    result = sentiment.analyze_sentiment(
        "Please reset my employee account password."
    )

    assert result["sentiment"] == "Neutral"
    assert result["score"] == 0.8765


def test_input_is_trimmed(monkeypatch):
    fake = FakeClassifier("positive", 0.95)

    monkeypatch.setattr(
        sentiment,
        "_load_classifier",
        lambda: fake,
    )

    sentiment.analyze_sentiment("   Thank you for your help.   ")

    assert fake.received_text == "Thank you for your help."


def test_classifier_receives_expected_options(monkeypatch):
    fake = FakeClassifier("neutral", 0.90)

    monkeypatch.setattr(
        sentiment,
        "_load_classifier",
        lambda: fake,
    )

    sentiment.analyze_sentiment("The application is loading.")

    assert fake.received_options == {
        "truncation": True,
        "max_length": 512,
    }


@pytest.mark.parametrize(
    "invalid_text",
    [
        "",
        "   ",
        None,
        123,
    ],
)
def test_invalid_ticket_text_is_rejected(invalid_text):
    with pytest.raises(
        ValueError,
        match="Ticket text cannot be empty",
    ):
        sentiment.analyze_sentiment(invalid_text)
