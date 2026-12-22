from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import bulk_upload
from backend.app.core.security import get_current_user


client = TestClient(app)


def setup_mock_database(monkeypatch, fetchone_results=None, fetchall_result=None, side_effect=None):
    connection = MagicMock()
    cursor = MagicMock()

    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor

    if fetchone_results is not None:
        cursor.fetchone.side_effect = fetchone_results

    cursor.fetchall.return_value = fetchall_result or []

    if side_effect:
        cursor.execute.side_effect = side_effect

    monkeypatch.setattr(
        bulk_upload,
        "get_connection",
        lambda: connection,
    )

    return cursor


def test_batch_details_success(monkeypatch):
    mock_batch = {
        "batch_id": "BATCH-001",
        "batch_status": "completed",
        "total_rows": 2,
    }

    mock_tickets = [
        {
            "ticket_id": "TKT-001",
            "ticket_title": "Login issue",
            "source_row_number": 2,
        },
        {
            "ticket_id": "TKT-002",
            "ticket_title": "Payment issue",
            "source_row_number": 3,
        },
    ]

    cursor = setup_mock_database(
        monkeypatch,
        fetchone_results=[mock_batch],
        fetchall_result=mock_tickets,
    )

    response = client.get("/api/tickets/batches/BATCH-001")

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["batch"] == mock_batch
    assert response.json()["tickets"] == mock_tickets
    assert cursor.execute.call_count == 2
    assert cursor.execute.call_args_list[0].args[1] == ("BATCH-001", "supervisor", 1, 1)
    assert cursor.execute.call_args_list[1].args[1] == ("BATCH-001", "supervisor", 1)


def test_batch_details_returns_404_when_not_found(monkeypatch):
    setup_mock_database(
        monkeypatch,
        fetchone_results=[None],
    )

    response = client.get("/api/tickets/batches/BATCH-MISSING")

    assert response.status_code == 404
    assert response.json()["detail"] == "Upload batch not found."


def test_batch_details_handles_database_error(monkeypatch):
    setup_mock_database(
        monkeypatch,
        side_effect=Exception("Database connection failed"),
    )

    response = client.get("/api/tickets/batches/BATCH-001")

    assert response.status_code == 500
    assert response.json()["detail"] == "Could not retrieve upload batch."


def test_support_user_can_access_owned_empty_batch(monkeypatch):
    from backend.app.main import app

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: {
            "id": 7,
            "name": "Uploader",
            "email": "uploader@example.com",
            "role": "support_team",
            "is_active": True,
        },
    )
    cursor = setup_mock_database(
        monkeypatch,
        fetchone_results=[{"batch_id": "BATCH-OWNED", "uploaded_by": 7}],
        fetchall_result=[],
    )

    response = client.get("/api/tickets/batches/BATCH-OWNED")

    assert response.status_code == 200
    assert response.json()["tickets"] == []
    assert "batch.uploaded_by = %s" in cursor.execute.call_args_list[0].args[0]
    assert cursor.execute.call_args_list[0].args[1] == (
        "BATCH-OWNED", "support_team", 7, 7
    )


def test_support_user_cannot_access_another_users_batch(monkeypatch):
    from backend.app.main import app

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: {
            "id": 7,
            "name": "Uploader",
            "email": "uploader@example.com",
            "role": "support_team",
            "is_active": True,
        },
    )
    cursor = setup_mock_database(
        monkeypatch,
        fetchone_results=[None],
    )

    response = client.get("/api/tickets/batches/BATCH-OTHER")

    assert response.status_code == 404
    assert "batch.uploaded_by = %s" in cursor.execute.call_args.args[0]
    assert cursor.execute.call_args.args[1] == (
        "BATCH-OTHER", "support_team", 7, 7
    )
