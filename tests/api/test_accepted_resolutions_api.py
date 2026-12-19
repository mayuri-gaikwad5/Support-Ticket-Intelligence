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


def test_accept_resolution_success(monkeypatch):
    mock_result = {
        "ticket_id": "TKT-TEST123",
        "accepted_resolutions": [
            {"resolution": "Reset the application password."}
        ],
    }

    cursor = setup_mock_database(
        monkeypatch,
        fetchone_result=mock_result,
    )

    response = client.post(
        "/api/tickets/TKT-TEST123/accepted-resolutions",
        json={
            "resolution": {
                "resolution": "Reset the application password."
            }
        },
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["ticket_id"] == "TKT-TEST123"
    assert response.json()["accepted_resolutions"] == mock_result["accepted_resolutions"]
    cursor.execute.assert_called_once()


def test_accept_resolution_returns_404_when_ticket_not_found(monkeypatch):
    setup_mock_database(monkeypatch, fetchone_result=None)

    response = client.post(
        "/api/tickets/TKT-MISSING/accepted-resolutions",
        json={"resolution": {"resolution": "Restart the application."}},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ticket not found."


def test_accept_resolution_rejects_empty_resolution():
    response = client.post(
        "/api/tickets/TKT-TEST123/accepted-resolutions",
        json={"resolution": {}},
    )

    assert response.status_code == 422


def test_accept_resolution_handles_database_error(monkeypatch):
    setup_mock_database(
        monkeypatch,
        side_effect=Exception("Database connection failed"),
    )

    response = client.post(
        "/api/tickets/TKT-TEST123/accepted-resolutions",
        json={"resolution": {"resolution": "Restart the application."}},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Could not save accepted resolution."
