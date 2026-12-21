import logging
from uuid import uuid4

from fastapi import HTTPException
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ai_engine.database.connection import get_connection
from ai_engine.knowledge_base.pipeline import analyze_knowledge_base_ticket
from ai_engine.priority.gemini_extractor import extract_impact_signals
from ai_engine.priority.priority_engine import determine_priority
from ai_engine.sentiment.sentiment_analyzer import analyze_sentiment
from ai_engine.summarization.ticket_summarizer import summarize_ticket

from backend.app.schemas.ticket import TicketSubmissionRequest

logger = logging.getLogger(__name__)


def process_ticket(
    request: TicketSubmissionRequest,
    submission_source: str = "manual",
    upload_batch_id: str | None = None,
    source_row_number: int | None = None,
    client_id: int | None = None,
    assigned_to: int | None = None,
    run_analysis: bool = True,
):
    ticket_id = f"TKT-{uuid4().hex.upper()}"
    description = request.description.strip()

    warnings = []
    kb_result = {}
    classification = {}
    bart = {}
    gemini = {}
    priority_result = {}
    priority_signals = None
    sentiment_result = {}
    summary_result = {}

    if run_analysis:
        # 1. Classification, knowledge-base results and team recommendation.
        try:
            kb_result = analyze_knowledge_base_ticket(
                description=description,
                top_k=5,
            )
    
            classification = kb_result.get("classification") or {}
            bart = classification.get("bart") or {}
            gemini = classification.get("gemini") or {}
    
        except Exception:
            logger.exception("Ticket classification failed")
            warnings.append(
                "Classification and knowledge-base analysis unavailable."
            )
    
        primary_category = (
            gemini.get("primary_category")
            if gemini.get("status") == "classified"
            else bart.get("predicted_category")
        )
    
        secondary_categories = gemini.get("secondary_categories") or []
        identified_issues = gemini.get("identified_issues") or []
    
        # 2. Priority analysis.
        try:
            priority_signals = extract_impact_signals(description)
            priority_result = determine_priority(
                signals=priority_signals,
                category=primary_category,
            )
        except Exception:
            logger.exception("Ticket priority analysis failed")
            warnings.append("Priority analysis unavailable.")
    
        # 3. Sentiment analysis.
        try:
            sentiment_result = analyze_sentiment(description)
        except Exception:
            logger.exception("Ticket sentiment analysis failed")
            warnings.append("Sentiment analysis unavailable.")
    
        # 4. AI-generated summary.
        try:
            summary_result = summarize_ticket(
                ticket_description=description,
                primary_category=primary_category,
                secondary_categories=secondary_categories,
                identified_issues=identified_issues,
            )
        except Exception:
            logger.exception("Ticket summarization failed")
            warnings.append("Ticket summary unavailable.")
    
    
    # 5. Prepare storage values.
    analysis_status = ("partial" if warnings else "analyzed") if run_analysis else "pending"

    bart_category = bart.get("predicted_category")
    bart_score = bart.get("category_score")
    gemini_category = gemini.get("primary_category")

    classification_status = classification.get(
        "classification_status",
        "unavailable",
    )

    priority = priority_result.get("priority")
    priority_status = priority_result.get("status", "unavailable")

    sentiment = sentiment_result.get("sentiment")
    sentiment_score = sentiment_result.get("score")

    team_recommendation = kb_result.get("team_recommendation")
    similar_tickets = kb_result.get("results") or []
    ticket_summary = summary_result.get("summary")

    # 6. Save ticket and analysis.
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    INSERT INTO submitted_tickets (
                        ticket_id,
                        ticket_title,
                        ticket_description,
                        customer_name,
                        customer_email,
                        analysis_status,
                        bart_primary_category,
                        bart_category_score,
                        gemini_primary_category,
                        gemini_secondary_categories,
                        classification_status,
                        priority,
                        priority_signals,
                        priority_status,
                        sentiment,
                        sentiment_score,
                        ticket_summary,
                        team_recommendation,
                        similar_tickets,
                        submission_source,
                        upload_batch_id,
                        source_row_number,
                        client_id,
                        assigned_to
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s
                    )
                    RETURNING id, ticket_id, ticket_status,
                              created_at, updated_at
                    """,
                    (
                        ticket_id,
                        request.title.strip(),
                        description,
                        request.customer_name.strip(),
                        request.customer_email.strip(),
                        analysis_status,
                        bart_category,
                        bart_score,
                        gemini_category,
                        Jsonb(secondary_categories),
                        classification_status,
                        priority,
                        Jsonb(priority_signals) if priority_signals else None,
                        priority_status,
                        sentiment,
                        sentiment_score,
                        ticket_summary,
                        Jsonb(team_recommendation) if team_recommendation else None,
                        Jsonb(similar_tickets),
                        submission_source,
                        upload_batch_id,
                        source_row_number,
                        client_id,
                        assigned_to,
                    ),
                )
                saved_ticket = cursor.fetchone()

        return {
            "success": True,
            "message": "Ticket submitted successfully.",
            "ticket": {
                "id": saved_ticket["id"],
                "ticket_id": saved_ticket["ticket_id"],
                "title": request.title,
                "description": description,
                "customer_name": request.customer_name,
                "customer_email": request.customer_email,
                "ticket_status": saved_ticket["ticket_status"],
                "created_at": saved_ticket["created_at"],
                "updated_at": saved_ticket["updated_at"],
            },
            **({"analysis": {
                "status": analysis_status,
                "classification": classification,
                "priority": {**priority_result, "signals": priority_signals},
                "sentiment": sentiment_result,
                "summary": summary_result,
                "team_recommendation": team_recommendation,
                "similar_tickets": similar_tickets,
            }} if run_analysis else {}),
            "warnings": warnings,
        }

    except Exception:
        logger.exception("Ticket database insertion failed")
        raise HTTPException(
            status_code=500,
            detail="Ticket could not be saved.",
        )
