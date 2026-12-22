from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import tickets


client = TestClient(app)

TEST_CATEGORIES = {
    "Account / Authentication": "Account access and login problems.",
    "General Inquiry": "Questions about existing software functionality.",
}


def mock_categories(monkeypatch):
    monkeypatch.setattr(tickets, "get_categories", lambda: TEST_CATEGORIES)


def setup_mock_database(monkeypatch, fetchone_results=None, side_effect=None):
    connection = MagicMock()
    cursor = MagicMock()

    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor

    if fetchone_results is not None:
        cursor.fetchone.side_effect = fetchone_results

    if side_effect:
        cursor.execute.side_effect = side_effect

    monkeypatch.setattr(
        tickets,
        "get_connection",
        lambda: connection,
    )

    return cursor


def test_classification_confirmation_success(monkeypatch):
    mock_categories(monkeypatch)
    primary = "Account / Authentication"

    mock_ticket = {
        "ticket_id": "TKT-TEST123",
        "ticket_description": "Unable to log in to the application.",
        "bart_primary_category": primary,
        "gemini_primary_category": primary,
        "gemini_secondary_categories": [],
    }

    mock_confirmation = {
        "id": 101,
        "created_at": "2026-12-19T10:00:00",
    }

    cursor = setup_mock_database(
        monkeypatch,
        fetchone_results=[mock_ticket, mock_confirmation],
    )

    monkeypatch.setattr(
        tickets,
        "recommend_teams",
        lambda **kwargs: {"primary_team": "Backend Development"},
    )

    response = client.post(
        "/api/tickets/TKT-TEST123/confirm-classification",
        json={
            "confirmed_primary_category": primary,
            "confirmed_secondary_categories": [],
        },
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["confirmation_id"] == 101
    assert response.json()["confirmed_primary_category"] == primary
    assert response.json()["team_recommendation_status"] == "available"
    assert cursor.execute.call_count == 3


def test_classification_confirmation_rejects_invalid_primary_category(monkeypatch):
    mock_categories(monkeypatch)
    response = client.post(
        "/api/tickets/TKT-TEST123/confirm-classification",
        json={
            "confirmed_primary_category": "Invalid Category",
            "confirmed_secondary_categories": [],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid primary category."


def test_classification_confirmation_rejects_duplicate_secondary_categories(monkeypatch):
    mock_categories(monkeypatch)
    category = "Account / Authentication"

    response = client.post(
        "/api/tickets/TKT-TEST123/confirm-classification",
        json={
            "confirmed_primary_category": category,
            "confirmed_secondary_categories": [
                "General Inquiry",
                "General Inquiry",
            ],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Duplicate secondary categories."


def test_classification_confirmation_rejects_primary_as_secondary(monkeypatch):
    mock_categories(monkeypatch)
    category = "Account / Authentication"

    response = client.post(
        "/api/tickets/TKT-TEST123/confirm-classification",
        json={
            "confirmed_primary_category": category,
            "confirmed_secondary_categories": [category],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Primary category cannot also be secondary."
    )


def test_classification_confirmation_returns_404_when_ticket_not_found(monkeypatch):
    mock_categories(monkeypatch)
    setup_mock_database(
        monkeypatch,
        fetchone_results=[None],
    )

    category = "Account / Authentication"

    response = client.post(
        "/api/tickets/TKT-MISSING/confirm-classification",
        json={
            "confirmed_primary_category": category,
            "confirmed_secondary_categories": [],
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ticket not found."


def test_classification_confirmation_handles_database_error(monkeypatch):
    mock_categories(monkeypatch)
    setup_mock_database(
        monkeypatch,
        side_effect=Exception("Database connection failed"),
    )

    category = next(iter(tickets.ALLOWED_CATEGORIES))

    response = client.post(
        "/api/tickets/TKT-TEST123/confirm-classification",
        json={
            "confirmed_primary_category": category,
            "confirmed_secondary_categories": [],
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Could not save category confirmation."
    )
