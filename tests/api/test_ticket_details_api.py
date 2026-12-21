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



def test_client_ticket_details_hide_internal_analysis(monkeypatch):
    from backend.app.core.security import get_current_user

    user = {"id": 15, "name": "Client", "email": "client@example.com", "role": "client", "is_active": True}
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)
    mock_ticket = {
        "ticket_id": "TKT-CLIENT",
        "ticket_title": "Login issue",
        "ticket_description": "Cannot log in.",
        "ticket_status": "Open",
        "client_id": user["id"],
        "analysis_status": "analyzed",
        "bart_category_score": 0.98,
        "bart_primary_category": "Technical Issue",
        "gemini_primary_category": "Technical Issue",
        "priority": "High",
        "sentiment": "Negative",
        "ticket_summary": "Internal summary",
        "similar_tickets": [],
    }
    setup_mock_database(monkeypatch, fetchone_result=mock_ticket)

    response = client.get("/api/tickets/TKT-CLIENT")
    assert response.status_code == 200
    ticket = response.json()["ticket"]
    assert ticket["ticket_id"] == "TKT-CLIENT"
    assert "analysis_status" not in ticket
    assert "bart_category_score" not in ticket
    assert "bart_primary_category" not in ticket
    assert "gemini_primary_category" not in ticket
    assert "priority" not in ticket
    assert "sentiment" not in ticket
    assert "ticket_summary" not in ticket
    app.dependency_overrides.pop(get_current_user, None)
