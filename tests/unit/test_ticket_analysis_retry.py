from unittest.mock import MagicMock

import pytest

from backend.app.services import ticket_service


def _mock_database(monkeypatch, ticket, saved_status):
    cursor = MagicMock()
    cursor.fetchone.side_effect = [
        ticket,
        {
            "ticket_id": ticket["ticket_id"],
            "analysis_status": saved_status,
            "assigned_to": 7,
            "updated_at": None,
        },
    ]
    cursor.__enter__.return_value = cursor

    connection = MagicMock()
    connection.cursor.return_value = cursor
    connection.__enter__.return_value = connection
    monkeypatch.setattr(ticket_service, "get_connection", lambda: connection)
    return cursor


def _mock_other_analysis_steps(monkeypatch):
    monkeypatch.setattr(
        ticket_service,
        "extract_impact_signals",
        lambda description: {"severity": "low"},
    )
    monkeypatch.setattr(
        ticket_service,
        "determine_priority",
        lambda signals, category: {"priority": "Low", "status": "available"},
    )
    monkeypatch.setattr(
        ticket_service,
        "analyze_sentiment",
        lambda description: {
            "sentiment": "Neutral",
            "score": 0.9,
            "sentiment_breakdown": ["Neutral"],
        },
    )
    monkeypatch.setattr(
        ticket_service,
        "summarize_ticket",
        lambda **kwargs: {"summary": "Ticket summary"},
    )


def test_gemini_unavailable_marks_existing_ticket_partial_and_retryable(monkeypatch):
    ticket = {
        "ticket_id": "TKT-GEMINI-RETRY",
        "ticket_description": "The application cannot generate reports.",
        "analysis_status": "pending",
        "assigned_to": None,
    }
    cursor = _mock_database(monkeypatch, ticket, "partial")
    _mock_other_analysis_steps(monkeypatch)

    monkeypatch.setattr(
        ticket_service,
        "analyze_knowledge_base_ticket",
        lambda **kwargs: {
            "classification": {
                "classification_status": "validation_unavailable",
                "bart": {"predicted_category": "Application Performance"},
                "gemini": {"status": "unavailable"},
            },
            "results": [],
            "team_recommendation": None,
        },
    )

    result = ticket_service.analyze_existing_ticket(
        ticket_id=ticket["ticket_id"],
        support_user_id=7,
    )

    assert result["analysis_status"] == "partial"
    assert any("Gemini classification validation unavailable" in warning
               for warning in result["warnings"])
    assert cursor.execute.call_count == 2


def test_successful_gemini_retry_marks_existing_ticket_analyzed(monkeypatch):
    ticket = {
        "ticket_id": "TKT-GEMINI-RETRY",
        "ticket_description": "The application cannot generate reports.",
        "analysis_status": "partial",
        "assigned_to": 7,
    }
    cursor = _mock_database(monkeypatch, ticket, "analyzed")
    _mock_other_analysis_steps(monkeypatch)

    monkeypatch.setattr(
        ticket_service,
        "analyze_knowledge_base_ticket",
        lambda **kwargs: {
            "classification": {
                "classification_status": "matched",
                "bart": {"predicted_category": "Application Performance"},
                "gemini": {
                    "status": "classified",
                    "primary_category": "Application Performance",
                    "secondary_categories": [],
                    "identified_issues": [],
                },
            },
            "results": [],
            "team_recommendation": None,
        },
    )

    result = ticket_service.analyze_existing_ticket(
        ticket_id=ticket["ticket_id"],
        support_user_id=7,
    )

    assert result["analysis_status"] == "analyzed"
    assert result["warnings"] == []
    assert cursor.execute.call_count == 2
