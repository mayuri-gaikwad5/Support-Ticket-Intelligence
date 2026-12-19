from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import bulk_upload


client = TestClient(app)


def setup_mock_database(monkeypatch, existing_ticket=None):
    connection = MagicMock()
    cursor = MagicMock()

    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor

    cursor.fetchone.return_value = existing_ticket

    monkeypatch.setattr(
        bulk_upload,
        "get_connection",
        lambda: connection,
    )

    return cursor


def test_bulk_upload_processes_valid_ticket_successfully(monkeypatch):
    cursor = setup_mock_database(monkeypatch)

    process_mock = MagicMock(
        return_value={
            "ticket": {"ticket_id": "TKT-001"},
            "warnings": [],
        }
    )

    monkeypatch.setattr(bulk_upload, "process_ticket", process_mock)

    csv_content = (
        "title,description,customer_name,customer_email\n"
        "Login issue,Unable to login,Mayuri,mayuri@example.com\n"
    )

    response = client.post(
        "/api/tickets/bulk-upload",
        files={"file": ("tickets.csv", csv_content, "text/csv")},
    )

    data = response.json()

    assert response.status_code == 200
    assert data["success"] is True
    assert data["total_rows"] == 1
    assert data["successful_rows"] == 1
    assert data["failed_rows"] == 0
    assert data["skipped_rows"] == 0
    assert data["batch_status"] == "completed"
    assert data["results"][0]["ticket_id"] == "TKT-001"

    process_mock.assert_called_once()
    assert cursor.execute.call_count == 3


def test_bulk_upload_skips_duplicate_rows_in_same_csv(monkeypatch):
    setup_mock_database(monkeypatch)

    process_mock = MagicMock(
        return_value={
            "ticket": {"ticket_id": "TKT-001"},
            "warnings": [],
        }
    )

    monkeypatch.setattr(bulk_upload, "process_ticket", process_mock)

    csv_content = (
        "title,description,customer_name,customer_email\n"
        "Login issue,Unable to login,Mayuri,mayuri@example.com\n"
        "Login issue,Unable to login,Another Customer,mayuri@example.com\n"
    )

    response = client.post(
        "/api/tickets/bulk-upload",
        files={"file": ("tickets.csv", csv_content, "text/csv")},
    )

    data = response.json()

    assert response.status_code == 200
    assert data["total_rows"] == 2
    assert data["successful_rows"] == 1
    assert data["skipped_rows"] == 1
    assert data["failed_rows"] == 0
    assert data["batch_status"] == "completed"
    assert data["results"][1]["status"] == "skipped"
    assert data["results"][1]["reason"] == "Duplicate ticket in this CSV."

    process_mock.assert_called_once()


def test_bulk_upload_skips_ticket_already_in_database(monkeypatch):
    setup_mock_database(monkeypatch, existing_ticket={"exists": 1})

    process_mock = MagicMock()
    monkeypatch.setattr(bulk_upload, "process_ticket", process_mock)

    csv_content = (
        "title,description,customer_name,customer_email\n"
        "Login issue,Unable to login,Mayuri,mayuri@example.com\n"
    )

    response = client.post(
        "/api/tickets/bulk-upload",
        files={"file": ("tickets.csv", csv_content, "text/csv")},
    )

    data = response.json()

    assert response.status_code == 200
    assert data["total_rows"] == 1
    assert data["successful_rows"] == 0
    assert data["skipped_rows"] == 1
    assert data["failed_rows"] == 0
    assert data["results"][0]["status"] == "skipped"
    assert data["results"][0]["reason"] == (
        "An identical ticket already exists."
    )

    process_mock.assert_not_called()


def test_bulk_upload_records_row_validation_failure(monkeypatch):
    setup_mock_database(monkeypatch)

    process_mock = MagicMock()
    monkeypatch.setattr(bulk_upload, "process_ticket", process_mock)

    csv_content = (
        "title,description,customer_name,customer_email\n"
        "AB,Unable to login,Mayuri,mayuri@example.com\n"
    )

    response = client.post(
        "/api/tickets/bulk-upload",
        files={"file": ("tickets.csv", csv_content, "text/csv")},
    )

    data = response.json()

    assert response.status_code == 200
    assert data["successful_rows"] == 0
    assert data["failed_rows"] == 1
    assert data["batch_status"] == "failed"
    assert data["results"][0]["status"] == "failed"

    process_mock.assert_not_called()
