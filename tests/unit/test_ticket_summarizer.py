from types import SimpleNamespace

import pytest

from ai_engine.summarization import ticket_summarizer


class FakeModels:
    def __init__(self, response_text):
        self.response_text = response_text
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(text=self.response_text)


class FakeClient:
    def __init__(self, response_text):
        self.models = FakeModels(response_text)


def test_summary_uses_original_ticket_as_only_factual_source(monkeypatch):
    fake_client = FakeClient(
        "The user cannot sign in to the application because the login page "
        "shows error AUTH-401. The ticket does not state whether other users "
        "are affected or identify a cause."
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        ticket_summarizer.genai,
        "Client",
        lambda api_key: fake_client,
    )

    result = ticket_summarizer.summarize_ticket(
        ticket_description=(
            "I cannot sign in to the application. The login page shows "
            "error AUTH-401."
        ),
        primary_category="Account / Authentication",
        secondary_categories=["Technical Issue"],
        identified_issues=[{"issue": "Possible authentication service failure"}],
    )

    assert result["summary"] == fake_client.models.calls[0]["contents"][:0] + (
        "The user cannot sign in to the application because the login page "
        "shows error AUTH-401. The ticket does not state whether other users "
        "are affected or identify a cause."
    )
    prompt = fake_client.models.calls[0]["contents"]
    assert "sole factual source" in prompt
    assert "must never add facts to the summary" in prompt
    assert "If an aspect is not mentioned, omit it" in prompt
    assert "Possible authentication service failure" in prompt


def test_summary_returns_trimmed_model_output(monkeypatch):
    fake_client = FakeClient("  The dashboard is slow.  ")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        ticket_summarizer.genai,
        "Client",
        lambda api_key: fake_client,
    )

    result = ticket_summarizer.summarize_ticket("The dashboard is slow.")

    assert result == {
        "summary": "The dashboard is slow.",
        "model": ticket_summarizer.MODEL_NAME,
    }


@pytest.mark.parametrize("description", ["", "   ", None, 123])
def test_summary_rejects_missing_or_invalid_description(description):
    with pytest.raises(ValueError, match="Ticket description is required"):
        ticket_summarizer.summarize_ticket(description)


def test_summary_requires_gemini_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="GEMINI_API_KEY is not configured"):
        ticket_summarizer.summarize_ticket("The dashboard is slow.")


def test_summary_rejects_empty_model_response(monkeypatch):
    fake_client = FakeClient("   ")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        ticket_summarizer.genai,
        "Client",
        lambda api_key: fake_client,
    )

    with pytest.raises(RuntimeError, match="Gemini returned an empty ticket summary"):
        ticket_summarizer.summarize_ticket("The dashboard is slow.")
