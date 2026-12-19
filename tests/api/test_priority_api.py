from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import priority

client = TestClient(app)


TEST_SIGNALS = {
    "security": "No",
    "scope": "Individual",
    "severity": "Degraded",
    "business_impact": "Important",
    "workaround": "Unknown",
}

TEST_RESULT = {
    "priority": "Medium",
    "reason": "The issue affects an individual user.",
}


def test_priority_analysis_success(monkeypatch):
    monkeypatch.setattr(
        priority,
        "extract_impact_signals",
        lambda description: TEST_SIGNALS,
    )
    monkeypatch.setattr(
        priority,
        "determine_priority",
        lambda signals, category=None: TEST_RESULT,
    )

    response = client.post(
        "/api/analyze-priority",
        json={"description": "The application is unavailable for one user."},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["signals"] == TEST_SIGNALS
    assert response.json()["priority"] == "Medium"


def test_priority_analysis_rejects_short_description():
    response = client.post(
        "/api/analyze-priority",
        json={"description": "Help"},
    )

    assert response.status_code == 422


def test_priority_analysis_handles_value_error(monkeypatch):
    monkeypatch.setattr(
        priority,
        "extract_impact_signals",
        lambda description: (_ for _ in ()).throw(
            ValueError("Invalid ticket description.")
        ),
    )

    response = client.post(
        "/api/analyze-priority",
        json={"description": "The application is not working."},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid ticket description."


def test_priority_analysis_handles_service_unavailable(monkeypatch):
    monkeypatch.setattr(
        priority,
        "extract_impact_signals",
        lambda description: (_ for _ in ()).throw(
            RuntimeError("Service unavailable.")
        ),
    )

    response = client.post(
        "/api/analyze-priority",
        json={"description": "The application is not working."},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Priority analysis service is currently unavailable."
    )


def test_priority_confirmation_success(monkeypatch):
    monkeypatch.setattr(
        priority,
        "determine_priority",
        lambda signals, category=None: TEST_RESULT,
    )

    response = client.post(
        "/api/confirm-priority",
        json={"signals": TEST_SIGNALS},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["confirmed_signals"] == TEST_SIGNALS
    assert response.json()["priority"] == "Medium"


def test_priority_confirmation_handles_value_error(monkeypatch):
    def mock_priority(signals, category=None):
        raise ValueError("Invalid priority signals.")

    monkeypatch.setattr(
        priority,
        "determine_priority",
        mock_priority,
    )

    response = client.post(
        "/api/confirm-priority",
        json={"signals": TEST_SIGNALS},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid priority signals."
