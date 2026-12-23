
import json

import pytest

from ai_engine.classification import category_classifier as bart
from ai_engine.classification import gemini_classifier as gemini
from ai_engine.classification import prompt_library


TEST_CATEGORIES = {
    "Account / Authentication": "Account access and login problems.",
    "New Dynamic Category": "A category added by a supervisor at runtime.",
}


def mock_dynamic_categories(monkeypatch):
    monkeypatch.setattr(bart, "get_categories", lambda: TEST_CATEGORIES)
    monkeypatch.setattr(gemini, "get_categories", lambda: TEST_CATEGORIES)
    monkeypatch.setattr(prompt_library, "get_categories", lambda: TEST_CATEGORIES)


def valid_signals_response():
    return {
        "status": "classified",
        "primary_category": "Account / Authentication",
        "secondary_categories": [],
        "identified_issues": [
            {
                "issue": "User cannot log in",
                "category": "Account / Authentication",
            }
        ],
        "reason": "The ticket reports an account login failure.",
    }


class FakeBartPipeline:
    def __init__(self, scope_result, category_result=None):
        self.scope_result = scope_result
        self.category_result = category_result
        self.calls = []

    def __call__(self, ticket_text, candidate_labels, hypothesis_template):
        self.calls.append(candidate_labels)

        if candidate_labels == bart.SCOPE_LABELS:
            return self.scope_result

        return self.category_result


def test_bart_classifies_in_scope_ticket(monkeypatch):
    category_name = "Account / Authentication"
    mock_dynamic_categories(monkeypatch)
    category_description = TEST_CATEGORIES[category_name]

    fake_pipeline = FakeBartPipeline(
        scope_result={
            "labels": [bart.SCOPE_LABELS[0], bart.SCOPE_LABELS[1]],
            "scores": [0.95, 0.05],
        },
        category_result={
            "labels": [category_description],
            "scores": [0.91],
        },
    )

    monkeypatch.setattr(bart, "load_classifier", lambda: fake_pipeline)

    result = bart.classify_ticket("I cannot log in to my account.")

    assert result["status"] == "classified"
    assert result["is_in_scope"] is True
    assert result["predicted_category"] == category_name
    assert result["category_score"] == 0.91
    assert result["category_scores"][category_name] == 0.91
    assert len(fake_pipeline.calls) == 2
    assert fake_pipeline.calls[1] == list(TEST_CATEGORIES.values())


def test_bart_marks_out_of_scope_ticket(monkeypatch):
    mock_dynamic_categories(monkeypatch)
    fake_pipeline = FakeBartPipeline(
        scope_result={
            "labels": [bart.SCOPE_LABELS[1], bart.SCOPE_LABELS[0]],
            "scores": [0.96, 0.04],
        }
    )

    monkeypatch.setattr(bart, "load_classifier", lambda: fake_pipeline)

    result = bart.classify_ticket("Suggest tourist places for my vacation.")

    assert result["status"] == "out_of_scope"
    assert result["is_in_scope"] is False
    assert result["predicted_category"] is None
    assert result["category_score"] is None
    assert result["category_scores"] == {}
    assert len(fake_pipeline.calls) == 1


@pytest.mark.parametrize("ticket_text", ["", "   ", None])
def test_bart_rejects_empty_ticket(ticket_text):
    with pytest.raises(ValueError, match="Ticket text cannot be empty"):
        bart.classify_ticket(ticket_text)


def make_fake_gemini_client(response_text):
    class FakeResponse:
        text = response_text

    class FakeModels:
        def generate_content(self, **kwargs):
            return FakeResponse()

    class FakeClient:
        models = FakeModels()

    return FakeClient()


def run_gemini_with_mock(monkeypatch, response_text):
    mock_dynamic_categories(monkeypatch)
    fake_client = make_fake_gemini_client(response_text)

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        gemini.genai,
        "Client",
        lambda api_key: fake_client,
    )

    return gemini.classify_ticket_with_gemini(
        "I cannot log in to my account."
    )


def test_gemini_accepts_valid_classification(monkeypatch):
    mock_dynamic_categories(monkeypatch)
    response = valid_signals_response()

    result = run_gemini_with_mock(
        monkeypatch,
        json.dumps(response),
    )

    assert result == response
    assert result["status"] == "classified"
    assert result["primary_category"] == "Account / Authentication"


def test_gemini_rejects_invalid_json(monkeypatch):
    with pytest.raises(ValueError, match="invalid JSON"):
        run_gemini_with_mock(monkeypatch, "not valid JSON")


def test_gemini_rejects_invalid_response_structure(monkeypatch):
    response = valid_signals_response()
    del response["reason"]

    with pytest.raises(ValueError, match="invalid response structure"):
        run_gemini_with_mock(monkeypatch, json.dumps(response))


def test_gemini_rejects_unknown_category(monkeypatch):
    mock_dynamic_categories(monkeypatch)
    response = valid_signals_response()
    response["primary_category"] = "Unknown Category"

    with pytest.raises(ValueError, match="invalid primary category"):
        run_gemini_with_mock(monkeypatch, json.dumps(response))


def test_gemini_rejects_duplicate_secondary_categories(monkeypatch):
    mock_dynamic_categories(monkeypatch)
    response = valid_signals_response()
    response["secondary_categories"] = [
        "New Dynamic Category",
        "Account / Authentication",
        "New Dynamic Category",
    ]

    with pytest.raises(ValueError, match="Duplicate secondary categories"):
        run_gemini_with_mock(monkeypatch, json.dumps(response))


def test_gemini_rejects_primary_category_in_secondary_list(monkeypatch):
    mock_dynamic_categories(monkeypatch)
    response = valid_signals_response()
    response["secondary_categories"] = [
        "Account / Authentication"
    ]

    with pytest.raises(ValueError, match="cannot also be secondary"):
        run_gemini_with_mock(monkeypatch, json.dumps(response))


def test_gemini_rejects_classified_response_without_primary(monkeypatch):
    mock_dynamic_categories(monkeypatch)
    response = valid_signals_response()
    response["primary_category"] = None

    with pytest.raises(ValueError, match="must have a primary category"):
        run_gemini_with_mock(monkeypatch, json.dumps(response))


def test_gemini_rejects_categories_for_out_of_scope_ticket(monkeypatch):
    mock_dynamic_categories(monkeypatch)
    response = valid_signals_response()
    response["status"] = "out_of_scope"

    with pytest.raises(ValueError, match="Out-of-scope tickets"):
        run_gemini_with_mock(monkeypatch, json.dumps(response))


def test_gemini_rejects_missing_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        gemini.classify_ticket_with_gemini(
            "I cannot log in to my account."
        )


@pytest.mark.parametrize(
    "ticket_description",
    ["", "    ", "Help"],
)
def test_gemini_rejects_short_descriptions(
    monkeypatch,
    ticket_description,
):
    with pytest.raises(ValueError, match="at least 5 characters"):
        gemini.classify_ticket_with_gemini(ticket_description)


def test_gemini_rejects_non_string_description():
    with pytest.raises(ValueError, match="must be a string"):
        gemini.classify_ticket_with_gemini(None)


def test_gemini_prompt_uses_database_managed_categories(monkeypatch):
    mock_dynamic_categories(monkeypatch)

    prompt = prompt_library.build_classification_prompt(
        "A ticket describing a newly supported issue."
    )

    assert "New Dynamic Category" in prompt
    assert TEST_CATEGORIES["New Dynamic Category"] in prompt
