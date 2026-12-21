from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import resolutions


client = TestClient(app)


def setup_mock_database(monkeypatch, fetchone_results):
    connection = MagicMock()
    cursor = MagicMock()
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    cursor.fetchone.side_effect = fetchone_results
    monkeypatch.setattr(resolutions, "get_connection", lambda: connection)
    return cursor


def test_decline_historical_resolution_is_recorded(monkeypatch):
    feedback = {
        "id": 12,
        "ticket_id": "TKT-CURRENT",
        "source_issue_id": "RES-9",
        "source_ticket_id": "TKT-SOURCE",
        "source_resolution_id": 9,
        "decision": "declined",
        "decision_reason": None,
        "acted_by": 1,
    }
    cursor = setup_mock_database(
        monkeypatch,
        [
            {"ticket_id": "TKT-CURRENT"},
            {"id": 9},
            feedback,
        ],
    )

    response = client.post(
        "/api/tickets/TKT-CURRENT/resolution-feedback",
        json={
            "source_issue_id": "RES-9",
            "source_ticket_id": "TKT-SOURCE",
            "source_resolution_id": 9,
            "decision": "declined",
        },
    )

    assert response.status_code == 200
    assert response.json()["feedback"]["decision"] == "declined"
    assert any(
        "ON CONFLICT (ticket_id, source_issue_id)" in str(call.args[0])
        for call in cursor.execute.call_args_list
    )


def test_accept_historical_resolution_is_recorded(monkeypatch):
    feedback = {
        "id": 13,
        "ticket_id": "TKT-CURRENT",
        "source_issue_id": "KB-11",
        "source_ticket_id": None,
        "source_resolution_id": None,
        "decision": "accepted",
        "decision_reason": None,
        "acted_by": 1,
    }
    setup_mock_database(
        monkeypatch,
        [{"ticket_id": "TKT-CURRENT"}, {"issue_id": "KB-11"}, feedback],
    )

    response = client.post(
        "/api/tickets/TKT-CURRENT/resolution-feedback",
        json={"source_issue_id": "KB-11", "decision": "accepted"},
    )

    assert response.status_code == 200
    assert response.json()["feedback"]["decision"] == "accepted"


def test_historical_resolution_feedback_rejects_invalid_decision():
    response = client.post(
        "/api/tickets/TKT-CURRENT/resolution-feedback",
        json={"source_issue_id": "KB-11", "decision": "ignore"},
    )

    assert response.status_code == 422


def test_historical_resolution_feedback_rejects_self_reference():
    response = client.post(
        "/api/tickets/TKT-CURRENT/resolution-feedback",
        json={
            "source_issue_id": "RES-9",
            "source_ticket_id": "TKT-CURRENT",
            "decision": "accepted",
        },
    )

    assert response.status_code == 400



def test_ticket_resolution_feedback_requires_source_identifiers(monkeypatch):
    setup_mock_database(monkeypatch, [{"ticket_id": "TKT-CURRENT"}])

    response = client.post(
        "/api/tickets/TKT-CURRENT/resolution-feedback",
        json={"source_issue_id": "RES-9", "decision": "accepted"},
    )

    assert response.status_code == 400
    assert "require source ticket and resolution identifiers" in response.json()["detail"]


def test_curated_feedback_rejects_ticket_resolution_identifiers(monkeypatch):
    setup_mock_database(monkeypatch, [{"ticket_id": "TKT-CURRENT"}])

    response = client.post(
        "/api/tickets/TKT-CURRENT/resolution-feedback",
        json={
            "source_issue_id": "KB-11",
            "source_ticket_id": "TKT-SOURCE",
            "source_resolution_id": 9,
            "decision": "accepted",
        },
    )

    assert response.status_code == 400
    assert "valid only for approved ticket-resolution" in response.json()["detail"]



def test_feedback_rejects_unknown_curated_knowledge_issue(monkeypatch):
    setup_mock_database(monkeypatch, [{"ticket_id": "TKT-CURRENT"}, None])

    response = client.post(
        "/api/tickets/TKT-CURRENT/resolution-feedback",
        json={"source_issue_id": "KB-DOES-NOT-EXIST", "decision": "declined"},
    )

    assert response.status_code == 400
    assert "curated Knowledge Base issue does not exist" in response.json()["detail"]
