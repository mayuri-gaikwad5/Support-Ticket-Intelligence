from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import bulk_upload


client = TestClient(app)


def setup_mock_database(monkeypatch, fetchall_result=None, fetchone_result=None, side_effect=None):
    connection = MagicMock()
    cursor = MagicMock()

    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    cursor.fetchall.return_value = fetchall_result or []
    cursor.fetchone.return_value = fetchone_result

    if side_effect:
        cursor.execute.side_effect = side_effect

    monkeypatch.setattr(
        bulk_upload,
        "get_connection",
        lambda: connection,
    )

    return cursor


def test_batch_listing_success(monkeypatch):
    batches = [
        {"batch_id": "BATCH-001", "batch_status": "completed"},
        {"batch_id": "BATCH-002", "batch_status": "partial"},
    ]

    cursor = setup_mock_database(
        monkeypatch,
        fetchall_result=batches,
    )
    cursor.fetchone.side_effect = [{"total": 2}]

    response = client.get("/api/tickets/batches")

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["total"] == 2
    assert response.json()["batches"] == batches
    assert cursor.execute.call_count == 2

    assert cursor.execute.call_args_list[0].args[1] == (
        "supervisor", 1, 1, 20, 0
    )
    assert cursor.execute.call_args_list[1].args[1] == (
        "supervisor", 1, 1
    )


def test_batch_listing_accepts_pagination(monkeypatch):
    cursor = setup_mock_database(
        monkeypatch,
        fetchall_result=[],
    )
    cursor.fetchone.side_effect = [{"total": 0}]

    response = client.get("/api/tickets/batches?limit=10&offset=5")

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert cursor.execute.call_count == 2

    first_query_params = cursor.execute.call_args_list[0].args[1]
    assert first_query_params == ("supervisor", 1, 1, 10, 5)


def test_batch_listing_rejects_invalid_limit():
    response = client.get("/api/tickets/batches?limit=0")
    assert response.status_code == 422


def test_batch_listing_rejects_negative_offset():
    response = client.get("/api/tickets/batches?offset=-1")
    assert response.status_code == 422


def test_batch_listing_handles_database_error(monkeypatch):
    setup_mock_database(
        monkeypatch,
        side_effect=Exception("Database connection failed"),
    )

    response = client.get("/api/tickets/batches")

    assert response.status_code == 500
    assert response.json()["detail"] == "Could not retrieve upload history."
