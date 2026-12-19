from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes import knowledge_base

client = TestClient(app)


def test_knowledge_base_recommendation_success(monkeypatch):
    mock_result = {
        "status": "candidate_match",
        "recommendations": [
            {
                "issue_id": 101,
                "title": "Application login failure",
                "similarity": 0.91,
            }
        ],
    }

    def mock_analysis(description, top_k=5):
        assert description == "Users cannot log in to the application."
        assert top_k == 5
        return mock_result

    monkeypatch.setattr(
        knowledge_base,
        "analyze_knowledge_base_ticket",
        mock_analysis,
    )

    response = client.post(
        "/api/knowledge-base/recommend",
        json={"description": "Users cannot log in to the application."},
    )

    assert response.status_code == 200
    assert response.json() == mock_result


def test_knowledge_base_accepts_custom_top_k(monkeypatch):
    def mock_analysis(description, top_k=5):
        return {"status": "no_candidates", "top_k": top_k}

    monkeypatch.setattr(
        knowledge_base,
        "analyze_knowledge_base_ticket",
        mock_analysis,
    )

    response = client.post(
        "/api/knowledge-base/recommend",
        json={
            "description": "The application is running slowly.",
            "top_k": 8,
        },
    )

    assert response.status_code == 200
    assert response.json()["top_k"] == 8


def test_knowledge_base_rejects_short_description():
    response = client.post(
        "/api/knowledge-base/recommend",
        json={"description": "Help"},
    )

    assert response.status_code == 422


def test_knowledge_base_rejects_invalid_top_k():
    for invalid_value in [0, 11]:
        response = client.post(
            "/api/knowledge-base/recommend",
            json={
                "description": "The application is running slowly.",
                "top_k": invalid_value,
            },
        )

        assert response.status_code == 422


def test_knowledge_base_handles_value_error(monkeypatch):
    def mock_analysis(description, top_k=5):
        raise ValueError("Invalid ticket description.")

    monkeypatch.setattr(
        knowledge_base,
        "analyze_knowledge_base_ticket",
        mock_analysis,
    )

    response = client.post(
        "/api/knowledge-base/recommend",
        json={"description": "The application is running slowly."},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid ticket description."


def test_knowledge_base_handles_unexpected_error(monkeypatch):
    def mock_analysis(description, top_k=5):
        raise RuntimeError("Unexpected internal error.")

    monkeypatch.setattr(
        knowledge_base,
        "analyze_knowledge_base_ticket",
        mock_analysis,
    )

    response = client.post(
        "/api/knowledge-base/recommend",
        json={"description": "The application is running slowly."},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Knowledge-base analysis failed."
