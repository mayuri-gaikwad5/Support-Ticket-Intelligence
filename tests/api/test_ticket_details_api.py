from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import tickets


client = TestClient(app)


def setup_mock_database(monkeypatch, fetchone_result=None, side_effect=None):
    connection = MagicMock()
    cursor = MagicMock()

    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    cursor.fetchone.return_value = fetchone_result

    if side_effect:
        cursor.execute.side_effect = side_effect

    monkeypatch.setattr(
        tickets,
        "get_connection",
        lambda: connection,
    )

    return cursor


def test_ticket_details_success(monkeypatch):
    mock_ticket = {
        "ticket_id": "TKT-TEST123",
        "ticket_title": "Login issue",
        "ticket_description": "Unable to log in to the application.",
        "ticket_status": "Open",
    }

    cursor = setup_mock_database(
        monkeypatch,
        fetchone_result=mock_ticket,
    )

    response = client.get("/api/tickets/TKT-TEST123")

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "ticket": mock_ticket,
    }
    cursor.execute.assert_called_once()


def test_ticket_details_returns_404_when_not_found(monkeypatch):
    setup_mock_database(monkeypatch, fetchone_result=None)

    response = client.get("/api/tickets/TKT-MISSING")

    assert response.status_code == 404
    assert response.json()["detail"] == "Ticket not found."


def test_ticket_details_handles_database_error(monkeypatch):
    setup_mock_database(
        monkeypatch,
        side_effect=Exception("Database connection failed"),
    )

    response = client.get("/api/tickets/TKT-TEST123")

    assert response.status_code == 500
    assert response.json()["detail"] == "Could not retrieve ticket."
