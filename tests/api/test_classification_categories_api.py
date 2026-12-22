from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from psycopg.errors import UniqueViolation

from backend.app.main import app
from backend.app.core import security
from backend.app.api.routes import classification_categories as categories_api


client = TestClient(app)

TEST_CATEGORIES = {
    "Technical Issue": "Software malfunction and unexpected errors.",
    "New Dynamic Category": "A category created by a supervisor at runtime.",
}


@pytest.fixture(autouse=True)
def clear_dependency_overrides():
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


def authenticate_as(role):
    app.dependency_overrides[security.get_current_user] = lambda: {
        "id": 10,
        "name": "Test User",
        "role": role,
        "is_active": True,
    }


def test_list_categories_requires_authentication():
    response = client.get("/api/classification-categories")

    assert response.status_code == 401


@pytest.mark.parametrize("role", ["supervisor", "support_team"])
def test_list_categories_allows_authorized_roles(monkeypatch, role):
    authenticate_as(role)
    monkeypatch.setattr(categories_api, "get_categories", lambda: TEST_CATEGORIES)

    response = client.get("/api/classification-categories")

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["categories"] == [
        {"name": name, "description": description}
        for name, description in TEST_CATEGORIES.items()
    ]


def test_list_categories_rejects_client_role():
    authenticate_as("client")

    response = client.get("/api/classification-categories")

    assert response.status_code == 403


def test_list_categories_returns_service_unavailable_when_store_fails(monkeypatch):
    authenticate_as("supervisor")

    def fail_to_load():
        raise RuntimeError("Database unavailable")

    monkeypatch.setattr(categories_api, "get_categories", fail_to_load)

    response = client.get("/api/classification-categories")

    assert response.status_code == 503
    assert response.json()["detail"] == "Classification categories are unavailable."


def mock_insert_connection(monkeypatch, execute_error=None):
    connection = MagicMock()
    cursor = MagicMock()
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    cursor.fetchone.return_value = {
        "id": 9,
        "name": "New Dynamic Category",
        "description": "A category created by a supervisor at runtime.",
    }
    if execute_error:
        cursor.execute.side_effect = execute_error
    monkeypatch.setattr(categories_api, "get_connection", lambda: connection)
    return cursor


def test_create_category_allows_supervisor(monkeypatch):
    authenticate_as("supervisor")
    cursor = mock_insert_connection(monkeypatch)

    response = client.post(
        "/api/classification-categories",
        json={
            "name": "  New Dynamic Category  ",
            "description": "  A category created by a supervisor at runtime.  ",
        },
    )

    assert response.status_code == 201
    assert response.json()["success"] is True
    assert response.json()["category"]["name"] == "New Dynamic Category"
    assert cursor.execute.call_args.args[1] == (
        "New Dynamic Category",
        "A category created by a supervisor at runtime.",
    )


def test_create_category_rejects_support_team_role():
    authenticate_as("support_team")

    response = client.post(
        "/api/classification-categories",
        json={
            "name": "New Dynamic Category",
            "description": "A category created by a supervisor at runtime.",
        },
    )

    assert response.status_code == 403


def test_create_category_rejects_client_role():
    authenticate_as("client")

    response = client.post(
        "/api/classification-categories",
        json={
            "name": "New Dynamic Category",
            "description": "A category created by a supervisor at runtime.",
        },
    )

    assert response.status_code == 403


def test_create_category_rejects_duplicate_name(monkeypatch):
    authenticate_as("supervisor")
    mock_insert_connection(monkeypatch, UniqueViolation("duplicate category"))

    response = client.post(
        "/api/classification-categories",
        json={
            "name": "New Dynamic Category",
            "description": "A category created by a supervisor at runtime.",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "A category with this name already exists."


def test_create_category_validates_required_fields():
    authenticate_as("supervisor")

    response = client.post(
        "/api/classification-categories",
        json={"name": "X", "description": "Short"},
    )

    assert response.status_code == 422
