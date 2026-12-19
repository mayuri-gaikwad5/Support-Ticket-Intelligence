from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import analysis

client = TestClient(app)


def test_classification_success(monkeypatch):
    mock_result = {
        "status": "classified",
        "is_in_scope": True,
        "predicted_category": "Technical Issue",
        "category_score": 0.95,
        "category_scores": {"Technical Issue": 0.95},
        "scope_scores": {"in_scope": 0.99},
    }

    monkeypatch.setattr(
        analysis,
        "classify_ticket",
        lambda description: mock_result,
    )

    response = client.post(
        "/api/classify-category",
        json={"description": "The application crashes when I upload a file."},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["predicted_category"] == "Technical Issue"
    assert response.json()["category_score"] == 0.95


def test_classification_rejects_short_description():
    response = client.post(
        "/api/classify-category",
        json={"description": "Help"},
    )

    assert response.status_code == 422


def test_classification_handles_value_error(monkeypatch):
    def mock_classifier(description):
        raise ValueError("Invalid ticket description.")

    monkeypatch.setattr(analysis, "classify_ticket", mock_classifier)

    response = client.post(
        "/api/classify-category",
        json={"description": "The application is not working."},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid ticket description."


def test_classification_handles_unexpected_error(monkeypatch):
    def mock_classifier(description):
        raise RuntimeError("Unexpected internal error.")

    monkeypatch.setattr(analysis, "classify_ticket", mock_classifier)

    response = client.post(
        "/api/classify-category",
        json={"description": "The application is not working."},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Category classification failed."
