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
            "customer_name": "Spoofed Name",
            "customer_email": "spoofed@example.com",
            "ticket_status": "Open",
        },
        "analysis": {},
        "warnings": [],
    }

    def mock_process_ticket(request, client_id=None):
        assert request.title == "Login issue"
        assert request.customer_name == "Test User"
        assert client_id == 1
        return mock_response

    monkeypatch.setattr(tickets, "process_ticket", mock_process_ticket)

    response = client.post(
        "/api/tickets",
        json={
            "title": "Login issue",
            "description": "Unable to log in to the application.",
            "customer_name": "Test User",
            "customer_email": "test@example.com",
        },
    )

    assert response.status_code == 201
    assert response.json() == mock_response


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
