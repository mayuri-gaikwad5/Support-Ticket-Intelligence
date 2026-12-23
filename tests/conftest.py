"""Shared authenticated test identity for API tests.

Legacy endpoint tests use TestClient without bearer tokens. Override only the
current-user dependency so those tests exercise their route/database behavior.
The override is reinstalled before every test because some role-specific tests
temporarily remove or replace it.
"""
import pytest
from fastapi import Request

from backend.app.main import app
from backend.app.core.security import get_current_user


def test_authenticated_user(request: Request):
    if request.url.path == "/api/tickets" and request.method == "POST":
        role = "client"
    elif request.url.path == "/api/tickets/bulk-upload" and request.method == "POST":
        role = "support_team"
    else:
        role = "supervisor"
    return {
        "id": 1,
        "name": "Test User",
        "email": "test@example.com",
        "role": role,
        "is_active": True,
    }


@pytest.fixture(autouse=True)
def install_authenticated_test_user():
    """Restore the default authenticated identity before each API/unit test."""
    app.dependency_overrides[get_current_user] = test_authenticated_user
