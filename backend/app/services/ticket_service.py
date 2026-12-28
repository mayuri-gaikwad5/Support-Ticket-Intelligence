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
    secondary_categories = []
    identified_issues = []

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
            if gemini.get("status") == "unavailable":
                warnings.append(
                    "Gemini classification validation unavailable; retry AI analysis when the service is available."
                )
    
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
    sentiment_breakdown = sentiment_result.get("sentiment_breakdown") or []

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
                        sentiment_breakdown,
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
                        %s, %s, %s, %s, %s, %s, %s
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
                        Jsonb(sentiment_breakdown),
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



def analyze_existing_ticket(ticket_id: str, support_user_id: int):
    """Run AI analysis for an existing client-submitted ticket without inserting a new ticket."""
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT ticket_id, ticket_description, analysis_status, assigned_to
                    FROM submitted_tickets
                    WHERE ticket_id = %s
                      AND client_id IS NOT NULL
                      AND (assigned_to IS NULL OR assigned_to = %s)
                    FOR UPDATE
                    """,
                    (ticket_id, support_user_id),
                )
                ticket = cursor.fetchone()

                if not ticket:
                    raise HTTPException(status_code=404, detail="Ticket not found or not available to your account.")

                analysis_status_before_run = ticket.get("analysis_status")

                if analysis_status_before_run not in {"pending", "partial"}:
                    raise HTTPException(
                        status_code=409,
                        detail="This ticket is not eligible for AI analysis.",
                    )

                if (
                    analysis_status_before_run == "partial"
                    and ticket.get("assigned_to") != support_user_id
                ):
                    raise HTTPException(
                        status_code=409,
                        detail="Only the Support Team member assigned to this partially analysed ticket can retry its analysis.",
                    )

                description = ticket["ticket_description"].strip()
                warnings = []
                kb_result = {}
                classification = {}
                bart = {}
                gemini = {}
                priority_result = {}
                priority_signals = None
                sentiment_result = {}
                summary_result = {}

                try:
                    kb_result = analyze_knowledge_base_ticket(description=description, top_k=5)
                    classification = kb_result.get("classification") or {}
                    bart = classification.get("bart") or {}
                    gemini = classification.get("gemini") or {}
                    if gemini.get("status") == "unavailable":
                        warnings.append(
                            "Gemini classification validation unavailable; retry AI analysis when the service is available."
                        )
                except Exception:
                    logger.exception("Ticket classification failed for %s", ticket_id)
                    warnings.append("Classification and knowledge-base analysis unavailable.")

                primary_category = (
                    gemini.get("primary_category")
                    if gemini.get("status") == "classified"
                    else bart.get("predicted_category")
                )
                secondary_categories = gemini.get("secondary_categories") or []
                identified_issues = gemini.get("identified_issues") or []

                try:
                    priority_signals = extract_impact_signals(description)
                    priority_result = determine_priority(
                        signals=priority_signals,
                        category=primary_category,
                    )
                except Exception:
                    logger.exception("Ticket priority analysis failed for %s", ticket_id)
                    warnings.append("Priority analysis unavailable.")

                try:
                    sentiment_result = analyze_sentiment(description)
                except Exception:
                    logger.exception("Ticket sentiment analysis failed for %s", ticket_id)
                    warnings.append("Sentiment analysis unavailable.")

                try:
                    summary_result = summarize_ticket(
                        ticket_description=description,
                        primary_category=primary_category,
                        secondary_categories=secondary_categories,
                        identified_issues=identified_issues,
                    )
                except Exception:
                    logger.exception("Ticket summarization failed for %s", ticket_id)
                    warnings.append("Ticket summary unavailable.")

                analysis_status = "partial" if warnings else "analyzed"
                priority = priority_result.get("priority")
                priority_status = priority_result.get("status", "unavailable")
                sentiment = sentiment_result.get("sentiment")
                sentiment_score = sentiment_result.get("score")
                sentiment_breakdown = sentiment_result.get("sentiment_breakdown") or []
                team_recommendation = kb_result.get("team_recommendation")
                similar_tickets = kb_result.get("results") or []
                ticket_summary = summary_result.get("summary")

                cursor.execute(
                    """
                    UPDATE submitted_tickets
                    SET assigned_to = %s,
                        analysis_status = %s,
                        bart_primary_category = %s,
                        bart_category_score = %s,
                        gemini_primary_category = %s,
                        gemini_secondary_categories = %s,
                        classification_status = %s,
                        priority = %s,
                        priority_signals = %s,
                        priority_status = %s,
                        sentiment = %s,
                        sentiment_score = %s,
                        sentiment_breakdown = %s,
                        ticket_summary = %s,
                        team_recommendation = %s,
                        similar_tickets = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = %s
                    RETURNING ticket_id, analysis_status, assigned_to, updated_at
                    """,
                    (
                        support_user_id,
                        analysis_status,
                        bart.get("predicted_category"),
                        bart.get("category_score"),
                        gemini.get("primary_category"),
                        Jsonb(secondary_categories),
                        classification.get("classification_status", "unavailable"),
                        priority,
                        Jsonb(priority_signals) if priority_signals else None,
                        priority_status,
                        sentiment,
                        sentiment_score,
                        Jsonb(sentiment_breakdown),
                        ticket_summary,
                        Jsonb(team_recommendation) if team_recommendation else None,
                        Jsonb(similar_tickets),
                        ticket_id,
                    ),
                )
                saved = cursor.fetchone()

        return {
            "success": True,
            "message": "AI analysis completed for the existing ticket.",
            "ticket_id": saved["ticket_id"],
            "analysis_status": saved["analysis_status"],
            "assigned_to": saved["assigned_to"],
            "updated_at": saved["updated_at"],
            "analysis": {
                "classification": classification,
                "priority": {**priority_result, "signals": priority_signals},
                "sentiment": sentiment_result,
                "summary": summary_result,
                "team_recommendation": team_recommendation,
                "similar_tickets": similar_tickets,
            },
            "warnings": warnings,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Existing ticket analysis failed for %s", ticket_id)
        raise HTTPException(status_code=500, detail="Could not analyse this ticket.")
