from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import auth


client = TestClient(app)


def mock_auth_database(monkeypatch, user):
    connection = MagicMock()
    cursor = MagicMock()
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    cursor.fetchone.return_value = user
    monkeypatch.setattr(auth, "get_connection", lambda: connection)
    return cursor


def test_client_registration_creates_client_account(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-that-is-at-least-32-characters")
    user = {
        "id": 21,
        "name": "New Client",
        "email": "client@example.com",
        "role": "client",
        "is_active": True,
        "created_at": "2026-12-20T10:00:00",
    }
    cursor = mock_auth_database(monkeypatch, user)

    response = client.post(
        "/api/auth/register",
        json={
            "name": "New Client",
            "email": " CLIENT@EXAMPLE.COM ",
            "password": "secure-pass-123",
        },
    )

    assert response.status_code == 201
    assert response.json()["user"]["role"] == "client"
    assert response.json()["access_token"]
    inserted_values = cursor.execute.call_args.args[1]
    assert inserted_values[1] == "client@example.com"
    assert inserted_values[2] != "secure-pass-123"
    assert inserted_values[3] == "client"


def test_login_accepts_valid_credentials(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-that-is-at-least-32-characters")
    user = {
        "id": 22,
        "name": "Existing Client",
        "email": "client@example.com",
        "password_hash": auth.hash_password("secure-pass-123"),
        "role": "client",
        "is_active": True,
    }
    mock_auth_database(monkeypatch, user)

    response = client.post(
        "/api/auth/login",
        json={"email": " CLIENT@example.com ", "password": "secure-pass-123"},
    )

    assert response.status_code == 200
    assert response.json()["access_token"]
    assert response.json()["user"]["email"] == "client@example.com"
    assert "password_hash" not in response.json()["user"]


def test_oauth2_token_accepts_swagger_form_credentials(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-that-is-at-least-32-characters")
    user = {
        "id": 25,
        "name": "Swagger Supervisor",
        "email": "supervisor@example.com",
        "password_hash": auth.hash_password("secure-pass-123"),
        "role": "supervisor",
        "is_active": True,
    }
    mock_auth_database(monkeypatch, user)

    response = client.post(
        "/api/auth/token",
        data={"username": "SUPERVISOR@example.com", "password": "secure-pass-123"},
    )

    assert response.status_code == 200
    assert response.json()["access_token"]
    assert response.json()["token_type"] == "bearer"
    assert "user" not in response.json()


def test_oauth2_token_rejects_invalid_credentials(monkeypatch):
    user = {
        "id": 26,
        "name": "Swagger Supervisor",
        "email": "supervisor@example.com",
        "password_hash": auth.hash_password("correct-password"),
        "role": "supervisor",
        "is_active": True,
    }
    mock_auth_database(monkeypatch, user)

    response = client.post(
        "/api/auth/token",
        data={"username": "supervisor@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password."


def test_login_rejects_invalid_password(monkeypatch):
    user = {
        "id": 23,
        "name": "Existing Client",
        "email": "client@example.com",
        "password_hash": auth.hash_password("correct-password"),
        "role": "client",
        "is_active": True,
    }
    mock_auth_database(monkeypatch, user)

    response = client.post(
        "/api/auth/login",
        json={"email": "client@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password."


def test_login_rejects_inactive_account(monkeypatch):
    user = {
        "id": 24,
        "name": "Inactive Client",
        "email": "inactive@example.com",
        "password_hash": auth.hash_password("secure-pass-123"),
        "role": "client",
        "is_active": False,
    }
    mock_auth_database(monkeypatch, user)

    response = client.post(
        "/api/auth/login",
        json={"email": "inactive@example.com", "password": "secure-pass-123"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password."


def test_registration_rejects_invalid_email():
    response = client.post(
        "/api/auth/register",
        json={
            "name": "New Client",
            "email": "not-an-email",
            "password": "secure-pass-123",
        },
    )

    assert response.status_code == 422


def test_registration_rejects_short_password():
    response = client.post(
        "/api/auth/register",
        json={
            "name": "New Client",
            "email": "client@example.com",
            "password": "short",
        },
    )

    assert response.status_code == 422



def test_supervisor_can_deactivate_support_user(monkeypatch):
    user = {
        "id": 31,
        "name": "Support Agent",
        "email": "agent@example.com",
        "role": "support_team",
        "is_active": False,
    }
    cursor = mock_auth_database(monkeypatch, user)

    response = client.patch(
        "/api/auth/support-users/31/status",
        json={"is_active": False},
    )

    assert response.status_code == 200
    assert response.json()["user"]["is_active"] is False
    assert response.json()["message"] == "Support Team account deactivated."
    assert cursor.execute.call_args.args[1] == (False, None, 31)


def test_supervisor_can_reactivate_support_user_with_new_password(monkeypatch):
    user = {
        "id": 32,
        "name": "Support Agent",
        "email": "agent@example.com",
        "role": "support_team",
        "is_active": True,
    }
    cursor = mock_auth_database(monkeypatch, user)

    response = client.patch(
        "/api/auth/support-users/32/status",
        json={"is_active": True, "new_password": "new-secure-pass"},
    )

    assert response.status_code == 200
    assert response.json()["user"]["is_active"] is True
    assert response.json()["message"] == "Support Team account reactivated and password updated."
    params = cursor.execute.call_args.args[1]
    assert params[0] is True
    assert params[1] == params[2]
    assert params[1] != "new-secure-pass"
    assert auth.verify_password("new-secure-pass", params[1])
    assert params[3] == 32


def test_reactivation_requires_new_password():
    response = client.patch(
        "/api/auth/support-users/33/status",
        json={"is_active": True},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "A new password is required when reactivating an account."


def test_support_user_status_update_returns_404_for_unknown_account(monkeypatch):
    mock_auth_database(monkeypatch, None)

    response = client.patch(
        "/api/auth/support-users/999/status",
        json={"is_active": False},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Support Team account not found."
