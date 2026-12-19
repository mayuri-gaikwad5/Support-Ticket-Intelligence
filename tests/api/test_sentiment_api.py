from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import sentiment

client = TestClient(app)


def test_sentiment_success(monkeypatch):
    mock_result = {
        "sentiment": "Negative",
        "score": 0.94,
    }

    monkeypatch.setattr(
        sentiment,
        "analyze_sentiment",
        lambda description: mock_result,
    )

    response = client.post(
        "/api/analyze-sentiment",
        json={"description": "I cannot access the application."},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["sentiment"] == "Negative"
    assert response.json()["score"] == 0.94


def test_sentiment_rejects_short_description():
    response = client.post(
        "/api/analyze-sentiment",
        json={"description": "Help"},
    )

    assert response.status_code == 422


def test_sentiment_handles_value_error(monkeypatch):
    def mock_analyzer(description):
        raise ValueError("Invalid ticket description.")

    monkeypatch.setattr(sentiment, "analyze_sentiment", mock_analyzer)

    response = client.post(
        "/api/analyze-sentiment",
        json={"description": "The application is not working."},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid ticket description."


def test_sentiment_handles_unexpected_error(monkeypatch):
    def mock_analyzer(description):
        raise RuntimeError("Unexpected internal error.")

    monkeypatch.setattr(sentiment, "analyze_sentiment", mock_analyzer)

    response = client.post(
        "/api/analyze-sentiment",
        json={"description": "The application is not working."},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Sentiment analysis failed."
