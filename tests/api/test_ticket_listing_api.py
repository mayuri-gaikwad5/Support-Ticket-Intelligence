from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import tickets


client = TestClient(app)


class MockCursor:
    def __init__(self):
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, params=()):
        self.calls.append((query, params))

    def fetchall(self):
        return [
            {
                "ticket_id": "TKT-TEST123",
                "ticket_title": "Login issue",
                "submission_source": "manual",
            }
        ]

    def fetchone(self):
        return {"total": 1}


class MockConnection:
    def __init__(self):
        self.cursor_instance = MockCursor()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def cursor(self, **kwargs):
        return self.cursor_instance


def test_ticket_listing_success(monkeypatch):
    connection = MockConnection()
    monkeypatch.setattr(tickets, "get_connection", lambda: connection)

    response = client.get("/api/tickets")

    assert response.status_code == 200
    data = response.json()

    assert data["success"] is True
    assert data["total"] == 1
    assert len(data["tickets"]) == 1
    assert data["tickets"][0]["ticket_id"] == "TKT-TEST123"


def test_ticket_listing_with_source_filter(monkeypatch):
    connection = MockConnection()
    monkeypatch.setattr(tickets, "get_connection", lambda: connection)

    response = client.get("/api/tickets?source=manual")

    assert response.status_code == 200

    query, params = connection.cursor_instance.calls[0]

    assert "submission_source = %s" in query
    assert params == ("manual", 20, 0)


def test_ticket_listing_rejects_invalid_source():
    response = client.get("/api/tickets?source=invalid")

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid submission source."


def test_ticket_listing_rejects_invalid_limit():
    response = client.get("/api/tickets?limit=101")

    assert response.status_code == 422


def test_ticket_listing_rejects_negative_offset():
    response = client.get("/api/tickets?offset=-1")

    assert response.status_code == 422
