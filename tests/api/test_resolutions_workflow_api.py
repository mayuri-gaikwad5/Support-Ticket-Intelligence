from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.security import get_current_user
from backend.app.api.routes import resolutions


client = TestClient(app)


def test_support_team_resolution_history_exposes_status_alias(monkeypatch):
    user = {
        "id": 7,
        "name": "Operator",
        "email": "operator@example.com",
        "role": "support_team",
        "is_active": True,
    }
    connection = MagicMock()
    cursor = MagicMock()
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    cursor.fetchone.return_value = {"ticket_id": "TKT-100"}
    cursor.fetchall.return_value = [
        {
            "id": 1,
            "ticket_id": "TKT-100",
            "attempt_number": 1,
            "resolution_status": "attempted",
            "status": "attempted",
        }
    ]

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)
    monkeypatch.setattr(resolutions, "get_connection", lambda: connection)

    response = client.get("/api/tickets/TKT-100/resolutions")

    assert response.status_code == 200
    assert response.json()["resolutions"][0]["status"] == "attempted"
    history_query = cursor.execute.call_args_list[-1].args[0]
    assert "r.resolution_status AS status" in history_query
    assert "r.status" not in history_query


def test_client_cannot_view_another_clients_resolution_history(monkeypatch):
    user = {
        "id": 21,
        "name": "Client",
        "email": "client@example.com",
        "role": "client",
        "is_active": True,
    }
    connection = MagicMock()
    cursor = MagicMock()
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    cursor.fetchone.return_value = None

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)
    monkeypatch.setattr(resolutions, "get_connection", lambda: connection)

    response = client.get("/api/tickets/TKT-OTHER/resolutions")

    assert response.status_code == 404
    assert response.json()["detail"] == "Ticket not found."
    cursor.execute.assert_called_once()


def test_client_cannot_create_resolution_attempt(monkeypatch):
    user = {
        "id": 22,
        "name": "Client",
        "email": "client@example.com",
        "role": "client",
        "is_active": True,
    }
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)

    response = client.post(
        "/api/tickets/TKT-100/resolutions",
        json={
            "root_cause": "Database connection issue",
            "resolution_steps": "Restarted the service",
        },
    )

    assert response.status_code == 403


def test_support_team_cannot_add_attempt_while_verified_resolution_is_current(monkeypatch):
    user = {
        "id": 7,
        "name": "Operator",
        "email": "operator@example.com",
        "role": "support_team",
        "is_active": True,
    }
    connection = MagicMock()
    cursor = MagicMock()
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    cursor.fetchone.side_effect = [
        {"ticket_id": "TKT-100"},
        {"id": 9},
    ]

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)
    monkeypatch.setattr(resolutions, "get_connection", lambda: connection)

    response = client.post(
        "/api/tickets/TKT-100/resolutions",
        json={
            "root_cause": "Database connection issue",
            "resolution_steps": "Restarted the service",
        },
    )

    assert response.status_code == 409
    assert "current resolution or a pending Supervisor review" in response.json()["detail"]
    assert cursor.execute.call_count == 2
