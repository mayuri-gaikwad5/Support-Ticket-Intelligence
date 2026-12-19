from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import summarization

client = TestClient(app)


def test_summarization_success(monkeypatch):
    mock_result = {
        "summary": "The user cannot access the application after the latest update."
    }

    def mock_summarizer(
        ticket_description,
        primary_category=None,
        secondary_categories=None,
        identified_issues=None,
    ):
        assert ticket_description == "The user cannot access the application."
        assert primary_category == "Account / Authentication"
        assert secondary_categories == ["Technical Issue"]
        return mock_result

    monkeypatch.setattr(
        summarization,
        "summarize_ticket",
        mock_summarizer,
    )

    response = client.post(
        "/api/summarize-ticket",
        json={
            "description": "The user cannot access the application.",
            "primary_category": "Account / Authentication",
            "secondary_categories": ["Technical Issue"],
            "identified_issues": [],
        },
    )

    assert response.status_code == 200
    assert response.json() == mock_result


def test_summarization_accepts_default_optional_fields(monkeypatch):
    def mock_summarizer(
        ticket_description,
        primary_category=None,
        secondary_categories=None,
        identified_issues=None,
    ):
        return {
            "summary": "Summary generated.",
            "received_secondary_categories": secondary_categories,
            "received_identified_issues": identified_issues,
        }

    monkeypatch.setattr(
        summarization,
        "summarize_ticket",
        mock_summarizer,
    )

    response = client.post(
        "/api/summarize-ticket",
        json={"description": "The application is running slowly."},
    )

    assert response.status_code == 200
    assert response.json()["received_secondary_categories"] == []
    assert response.json()["received_identified_issues"] == []


def test_summarization_rejects_short_description():
    response = client.post(
        "/api/summarize-ticket",
        json={"description": "Help"},
    )

    assert response.status_code == 422


def test_summarization_handles_value_error(monkeypatch):
    def mock_summarizer(**kwargs):
        raise ValueError("Invalid ticket description.")

    monkeypatch.setattr(
        summarization,
        "summarize_ticket",
        mock_summarizer,
    )

    response = client.post(
        "/api/summarize-ticket",
        json={"description": "The application is running slowly."},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid ticket description."


def test_summarization_handles_unexpected_error(monkeypatch):
    def mock_summarizer(**kwargs):
        raise RuntimeError("Unexpected internal error.")

    monkeypatch.setattr(
        summarization,
        "summarize_ticket",
        mock_summarizer,
    )

    response = client.post(
        "/api/summarize-ticket",
        json={"description": "The application is running slowly."},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Ticket summarization failed."
