from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import bulk_upload


client = TestClient(app)


def setup_mock_database(monkeypatch, batch=None, tickets=None, side_effect=None):
    connection = MagicMock()
    cursor = MagicMock()

    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor

    cursor.fetchone.return_value = batch
    cursor.fetchall.return_value = tickets or []

    if side_effect:
        cursor.execute.side_effect = side_effect

    monkeypatch.setattr(
        bulk_upload,
        "get_connection",
        lambda: connection,
    )

    return cursor


def test_batch_export_success(monkeypatch):
    ticket = {
        "ticket_id": "TKT-001",
        "ticket_title": "Login issue",
        "ticket_description": "Unable to login",
        "customer_name": "Test Customer",
        "customer_email": "customer@example.com",
        "priority": "Medium",
        "priority_signals": {
            "security": "No",
            "scope": "Individual",
            "severity": "Degraded",
            "business_impact": "Important",
            "workaround": "Unavailable",
        },
        "team_recommendation": {"primary": "Backend Development"},
        "accepted_resolutions": [{"title": "Reset password"}],
        "source_row_number": 2,
    }

    cursor = setup_mock_database(
        monkeypatch,
        batch={"batch_id": "BATCH-001"},
        tickets=[ticket],
    )

    response = client.get(
        "/api/tickets/batches/BATCH-001/export"
    )

    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert 'attachment; filename="analysed_BATCH-001.csv"' in (
        response.headers["content-disposition"]
    )

    assert "ticket_id" in response.text
    assert "TKT-001" in response.text
    assert "Login issue" in response.text
    assert "Individual" in response.text
    assert "Backend Development" in response.text
    assert cursor.execute.call_count == 2
    assert cursor.execute.call_args_list[0].args[1] == ("BATCH-001", "supervisor", 1, 1)
    assert cursor.execute.call_args_list[1].args[1] == ("BATCH-001", "supervisor", 1)


def test_batch_export_returns_404_when_batch_not_found(monkeypatch):
    setup_mock_database(
        monkeypatch,
        batch=None,
    )

    response = client.get(
        "/api/tickets/batches/BATCH-MISSING/export"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Upload batch not found."


def test_batch_export_returns_header_only_csv_when_no_tickets(monkeypatch):
    setup_mock_database(
        monkeypatch,
        batch={"batch_id": "BATCH-001"},
        tickets=[],
    )

    response = client.get(
        "/api/tickets/batches/BATCH-001/export"
    )

    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "ticket_id" in response.text
    assert "ticket_title" in response.text
    assert "TKT-" not in response.text


def test_batch_export_handles_database_error(monkeypatch):
    setup_mock_database(
        monkeypatch,
        side_effect=Exception("Database connection failed"),
    )

    response = client.get(
        "/api/tickets/batches/BATCH-001/export"
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Could not export analysed tickets."
    )
