from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.security import get_current_user


client = TestClient(app)


def request_as(monkeypatch, user, method, path, **kwargs):
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)
    return getattr(client, method)(path, **kwargs)


def test_client_cannot_create_support_team_account(monkeypatch):
    response = request_as(
        monkeypatch,
        {"id": 10, "name": "Client", "email": "client@example.com", "role": "client", "is_active": True},
        "post",
        "/api/auth/support-users",
        json={"name": "New Operator", "email": "operator@example.com", "password": "password123"},
    )

    assert response.status_code == 403


def test_support_team_cannot_approve_knowledge_candidate(monkeypatch):
    response = request_as(
        monkeypatch,
        {"id": 11, "name": "Operator", "email": "operator@example.com", "role": "support_team", "is_active": True},
        "post",
        "/api/knowledge-candidates/1/decision",
        json={"decision": "approved"},
    )

    assert response.status_code == 403


def test_supervisor_cannot_record_operator_resolution_attempt(monkeypatch):
    response = request_as(
        monkeypatch,
        {"id": 12, "name": "Supervisor", "email": "supervisor@example.com", "role": "supervisor", "is_active": True},
        "post",
        "/api/tickets/TKT-TEST/resolutions",
        json={"root_cause": "Database connection issue", "resolution_steps": "Restarted the service"},
    )

    assert response.status_code == 403



def test_client_cannot_call_standalone_ai_analysis_endpoints(monkeypatch):
    user = {"id": 13, "name": "Client", "email": "client@example.com", "role": "client", "is_active": True}
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)

    requests = [
        ("post", "/api/classify-category", {"description": "Unable to log in to my account."}),
        ("post", "/api/analyze-priority", {"description": "Unable to log in to my account."}),
        ("post", "/api/analyze-sentiment", {"description": "Unable to log in to my account."}),
        ("post", "/api/knowledge-base/recommend", {"description": "Unable to log in to my account."}),
        ("post", "/api/summarize-ticket", {"description": "Unable to log in to my account."}),
    ]

    for method, path, payload in requests:
        response = getattr(client, method)(path, json=payload)
        assert response.status_code == 403, path

    app.dependency_overrides.pop(get_current_user, None)



def test_client_cannot_trigger_manual_ticket_analysis(monkeypatch):
    user = {"id": 13, "name": "Client", "email": "client@example.com", "role": "client", "is_active": True}
    response = request_as(
        monkeypatch,
        user,
        "post",
        "/api/tickets/TKT-CLIENT/analyze",
        json={},
    )
    assert response.status_code == 403


def test_supervisor_cannot_trigger_manual_ticket_analysis(monkeypatch):
    user = {"id": 14, "name": "Supervisor", "email": "supervisor@example.com", "role": "supervisor", "is_active": True}
    response = request_as(
        monkeypatch,
        user,
        "post",
        "/api/tickets/TKT-CLIENT/analyze",
        json={},
    )
    assert response.status_code == 403
    app.dependency_overrides.pop(get_current_user, None)



def test_support_team_account_status_is_supervisor_only(monkeypatch):
    user = {
        "id": 15,
        "name": "Support Agent",
        "email": "agent@example.com",
        "role": "support_team",
        "is_active": True,
    }
    response = request_as(
        monkeypatch,
        user,
        "patch",
        "/api/auth/support-users/31/status",
        json={"is_active": False},
    )
    assert response.status_code == 403
