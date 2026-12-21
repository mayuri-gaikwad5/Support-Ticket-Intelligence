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


def test_ticket_status_update_success(monkeypatch):
    mock_result = {
        "ticket_id": "TKT-TEST123",
        "ticket_status": "In Progress",
        "updated_at": "2026-12-19T10:00:00",
    }

    cursor = setup_mock_database(
        monkeypatch,
        fetchone_result=mock_result,
    )

    response = client.patch(
        "/api/tickets/TKT-TEST123/status",
        json={"status": "In Progress"},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["ticket_id"] == "TKT-TEST123"
    assert response.json()["ticket_status"] == "In Progress"
    assert cursor.execute.call_count == 2
    assert "UPDATE submitted_tickets" in cursor.execute.call_args_list[0].args[0]
    assert "UPDATE ticket_resolutions" in cursor.execute.call_args_list[1].args[0]


def test_ticket_status_update_rejects_invalid_status():
    response = client.patch(
        "/api/tickets/TKT-TEST123/status",
        json={"status": "Pending"},
    )

    assert response.status_code == 422


def test_ticket_status_update_returns_404_when_ticket_not_found(monkeypatch):
    setup_mock_database(monkeypatch, fetchone_result=None)

    response = client.patch(
        "/api/tickets/TKT-MISSING/status",
        json={"status": "In Progress"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ticket not found."


def test_ticket_status_update_handles_database_error(monkeypatch):
    setup_mock_database(
        monkeypatch,
        side_effect=Exception("Database connection failed"),
    )

    response = client.patch(
        "/api/tickets/TKT-TEST123/status",
        json={"status": "In Progress"},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Could not update ticket status."



def test_ticket_status_update_rejects_manual_resolved_status():
    response = client.patch(
        "/api/tickets/TKT-TEST123/status",
        json={"status": "Resolved"},
    )

    assert response.status_code == 400
    assert "only after a Supervisor approves" in response.json()["detail"]


def test_reopening_ticket_deactivates_current_resolution(monkeypatch):
    cursor = setup_mock_database(
        monkeypatch,
        fetchone_result={
            "ticket_id": "TKT-TEST123",
            "ticket_status": "In Progress",
            "updated_at": "2026-12-20T10:00:00",
        },
    )

    response = client.patch(
        "/api/tickets/TKT-TEST123/status",
        json={"status": "In Progress"},
    )

    assert response.status_code == 200
    assert cursor.execute.call_count == 2
    assert "UPDATE ticket_resolutions" in cursor.execute.call_args_list[1].args[0]
    assert "SET is_current = FALSE" in cursor.execute.call_args_list[1].args[0]
