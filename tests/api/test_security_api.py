from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import jwt
import pytest
from fastapi import HTTPException

from backend.app.core import security


def setup_security_database(monkeypatch, user):
    connection = MagicMock()
    cursor = MagicMock()
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    cursor.fetchone.return_value = user
    monkeypatch.setattr(security, "get_connection", lambda: connection)
    return cursor


def test_current_user_accepts_valid_active_user(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-that-is-at-least-32-characters")
    user = {
        "id": 31,
        "name": "Active Client",
        "email": "active@example.com",
        "role": "client",
        "is_active": True,
    }
    setup_security_database(monkeypatch, user)
    token = security.create_access_token(user_id=31, role="client")

    result = security.get_current_user(token=token)

    assert result == user


def test_current_user_rejects_inactive_user(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-that-is-at-least-32-characters")
    user = {
        "id": 32,
        "name": "Inactive Client",
        "email": "inactive@example.com",
        "role": "client",
        "is_active": False,
    }
    setup_security_database(monkeypatch, user)
    token = security.create_access_token(user_id=32, role="client")

    with pytest.raises(HTTPException) as error:
        security.get_current_user(token=token)

    assert error.value.status_code == 401


def test_current_user_rejects_expired_token(monkeypatch):
    secret = "test-secret-key-that-is-at-least-32-characters"
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    token = jwt.encode(
        {
            "sub": "33",
            "role": "client",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        secret,
        algorithm="HS256",
    )

    with pytest.raises(HTTPException) as error:
        security.get_current_user(token=token)

    assert error.value.status_code == 401


def test_current_user_rejects_malformed_token(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-that-is-at-least-32-characters")

    with pytest.raises(HTTPException) as error:
        security.get_current_user(token="not-a-valid-jwt")

    assert error.value.status_code == 401
