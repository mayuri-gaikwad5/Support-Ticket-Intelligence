import json

from ai_engine.prompts.classification_prompts import build_classification_prompt
from ai_engine.prompts.priority_prompts import IMPACT_EXTRACTION_PROMPT
from ai_engine.prompts.team_recommendation_prompts import (
    build_team_recommendation_prompt,
)
from ai_engine.prompts.summarization_prompts import build_ticket_summary_prompt


def test_classification_prompt_uses_runtime_categories(monkeypatch):
    categories = {
        "Account / Authentication": "Login and account access.",
        "Runtime Category": "A category configured at runtime.",
    }
    monkeypatch.setattr(
        "ai_engine.prompts.classification_prompts.get_categories",
        lambda: categories,
    )

    prompt = build_classification_prompt("Cannot log in.")

    assert "- Runtime Category: A category configured at runtime." in prompt
    assert "Account / Authentication, Runtime Category" in prompt
    assert "Return valid JSON only" in prompt


def test_priority_prompt_retains_ticket_placeholder_and_json_example():
    assert "{ticket_description}" in IMPACT_EXTRACTION_PROMPT
    assert '"security": "Unknown"' in IMPACT_EXTRACTION_PROMPT
    assert '"workaround": "Unknown"' in IMPACT_EXTRACTION_PROMPT


def test_team_recommendation_prompt_serializes_context():
    context = {
        "ticket_description": "The API returns HTTP 500.",
        "available_teams": ["Backend Development"],
    }

    prompt = build_team_recommendation_prompt(context)

    assert json.dumps(context, indent=2) in prompt
    assert '"primary_team": "team name or null"' in prompt
    assert '"recommended_teams": [' in prompt


def test_summary_prompt_preserves_original_ticket_and_context():
    prompt = build_ticket_summary_prompt(
        ticket_description="The dashboard displays error DASH-01.",
        primary_category="Application Performance",
        secondary_categories=["Technical Issue"],
        identified_issues=[{"issue": "Dashboard error"}],
    )

    assert "<original_ticket>" in prompt
    assert "The dashboard displays error DASH-01." in prompt
    assert "Primary category: Application Performance" in prompt
    assert "Secondary categories: ['Technical Issue']" in prompt
    assert "Treat the original ticket as the sole factual source." in prompt
