from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import tickets


client = TestClient(app)


def test_ticket_submission_success(monkeypatch):
    mock_response = {
        "success": True,
        "message": "Ticket submitted successfully.",
        "ticket": {
            "id": 1,
            "ticket_id": "TKT-TEST123",
            "title": "Login issue",
            "description": "Unable to log in to the application.",
            "customer_name": "Test User",
            "customer_email": "test@example.com",
            "ticket_status": "Open",
        },
        "analysis": {},
        "warnings": [],
    }

    def mock_process_ticket(request, client_id=None, run_analysis=True):
        assert request.title == "Login issue"
        assert request.customer_name == "Test User"
        assert client_id == 1
        assert run_analysis is False
        return {**mock_response}

    monkeypatch.setattr(tickets, "process_ticket", mock_process_ticket)

    response = client.post(
        "/api/tickets",
        json={
            "title": "Login issue",
            "description": "Unable to log in to the application.",
            "customer_name": "Spoofed Name",
            "customer_email": "spoofed@example.com",
        },
    )

    assert response.status_code == 201
    expected = {
        **mock_response,
        "message": "Ticket submitted successfully. The support team will review it.",
    }
    expected.pop("analysis")
    expected.pop("warnings")
    assert response.json() == expected
    assert "analysis" not in response.json()
    assert "warnings" not in response.json()


def test_ticket_submission_rejects_short_title():
    response = client.post(
        "/api/tickets",
        json={
            "title": "AB",
            "description": "Unable to log in to the application.",
            "customer_name": "Test User",
            "customer_email": "test@example.com",
        },
    )

    assert response.status_code == 422


def test_ticket_submission_rejects_short_description():
    response = client.post(
        "/api/tickets",
        json={
            "title": "Login issue",
            "description": "Help",
            "customer_name": "Test User",
            "customer_email": "test@example.com",
        },
    )

    assert response.status_code == 422


def test_ticket_submission_rejects_invalid_customer_name():
    response = client.post(
        "/api/tickets",
        json={
            "title": "Login issue",
            "description": "Unable to log in to the application.",
            "customer_name": "A",
            "customer_email": "test@example.com",
        },
    )

    assert response.status_code == 422


def test_ticket_submission_rejects_missing_customer_email():
    response = client.post(
        "/api/tickets",
        json={
            "title": "Login issue",
            "description": "Unable to log in to the application.",
            "customer_name": "Test User",
        },
    )

    assert response.status_code == 422



def test_support_team_can_submit_and_auto_assign_ticket(monkeypatch):
    from backend.app.core.security import get_current_user

    user = {"id": 22, "name": "Operator", "email": "operator@example.com", "role": "support_team", "is_active": True}
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)

    mock_response = {
        "success": True,
        "message": "Ticket submitted successfully.",
        "ticket": {"id": 2, "ticket_id": "TKT-SUPPORT", "title": "Report issue"},
        "analysis": {"status": "analyzed"},
        "warnings": [],
    }

    def mock_process_ticket(request, assigned_to=None, run_analysis=True):
        assert assigned_to == user["id"]
        assert run_analysis is True
        return mock_response

    monkeypatch.setattr(tickets, "process_ticket", mock_process_ticket)
    response = client.post(
        "/api/tickets",
        json={
            "title": "Report issue",
            "description": "Unable to generate the monthly report.",
            "customer_name": "Customer Name",
            "customer_email": "customer@example.com",
        },
    )
    assert response.status_code == 201
    assert response.json()["analysis"]["status"] == "analyzed"
    app.dependency_overrides.pop(get_current_user, None)
