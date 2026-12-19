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


def test_priority_confirmation_success(monkeypatch):
    mock_ticket = {
        "ticket_id": "TKT-TEST123",
        "confirmed_primary_category": "Technical Issue",
        "gemini_primary_category": "Technical Issue",
        "bart_primary_category": "Technical Issue",
    }

    mock_priority_result = {
        "priority": "High",
        "status": "confirmed",
    }

    cursor = setup_mock_database(
        monkeypatch,
        fetchone_result=mock_ticket,
    )

    monkeypatch.setattr(
        tickets,
        "determine_priority",
        lambda signals, category: mock_priority_result,
    )

    signals = {
        "security": "No",
        "scope": "Individual",
        "severity": "Degraded",
        "business_impact": "Important",
        "workaround": "Unavailable",
    }

    response = client.post(
        "/api/tickets/TKT-TEST123/confirm-priority",
        json={"signals": signals},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["ticket_id"] == "TKT-TEST123"
    assert response.json()["confirmed_signals"] == signals
    assert response.json()["priority"] == "High"
    assert response.json()["status"] == "confirmed"
    assert cursor.execute.call_count == 2


def test_priority_confirmation_returns_404_when_ticket_not_found(monkeypatch):
    setup_mock_database(monkeypatch, fetchone_result=None)

    response = client.post(
        "/api/tickets/TKT-MISSING/confirm-priority",
        json={"signals": {"severity": "Minor"}},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ticket not found."


def test_priority_confirmation_handles_invalid_signals(monkeypatch):
    mock_ticket = {
        "ticket_id": "TKT-TEST123",
        "confirmed_primary_category": "Technical Issue",
        "gemini_primary_category": "Technical Issue",
        "bart_primary_category": "Technical Issue",
    }

    setup_mock_database(
        monkeypatch,
        fetchone_result=mock_ticket,
    )

    def mock_determine_priority(signals, category):
        raise ValueError("Invalid priority signals.")

    monkeypatch.setattr(
        tickets,
        "determine_priority",
        mock_determine_priority,
    )

    response = client.post(
        "/api/tickets/TKT-TEST123/confirm-priority",
        json={"signals": {"severity": "Invalid"}},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid priority signals."


def test_priority_confirmation_handles_database_error(monkeypatch):
    setup_mock_database(
        monkeypatch,
        side_effect=Exception("Database connection failed"),
    )

    response = client.post(
        "/api/tickets/TKT-TEST123/confirm-priority",
        json={"signals": {"severity": "Minor"}},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Could not save priority confirmation."
    )
