
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ai_engine.database.connection import get_connection
from ai_engine.classification.prompt_library import CATEGORIES
from ai_engine.priority.priority_engine import determine_priority
from ai_engine.team_recommendation.team_recommender import recommend_teams

from backend.app.schemas.ticket import (
    TicketSubmissionRequest,
    AcceptedResolutionRequest,
    TicketStatusRequest,
)

from backend.app.services.ticket_service import process_ticket
from backend.app.core.security import get_current_user, require_roles


logger = logging.getLogger(__name__)

router = APIRouter()

ALLOWED_CATEGORIES = set(CATEGORIES.keys())

TEMPORARY_GEMINI_ERROR_CODES = {429, 500, 502, 503, 504}


# ============================================================
# HUMAN REVIEW REQUEST SCHEMAS
# ============================================================

class TicketClassificationConfirmationRequest(BaseModel):
    confirmed_primary_category: str = Field(
        min_length=1,
        max_length=100,
    )
    confirmed_secondary_categories: list[str] = Field(
        default_factory=list,
    )


class TicketPriorityConfirmationRequest(BaseModel):
    signals: dict


# ============================================================
# SINGLE TICKET SUBMISSION
# ============================================================

@router.post("/tickets", status_code=201)
def create_ticket(
    request: TicketSubmissionRequest,
    user: dict = Depends(require_roles('client', 'support_team')),
):
    if user["role"] == "client":
        request.customer_name = user["name"]
        request.customer_email = user["email"]
        result = process_ticket(request, client_id=user["id"], run_analysis=True)
        result.pop("analysis", None)
        result.pop("warnings", None)
        result["message"] = "Ticket submitted successfully. The support team will review it."
        return result

    return process_ticket(request, assigned_to=user["id"], run_analysis=True)


# ============================================================
# LIST TICKETS
# ============================================================

@router.get("/tickets")
def list_tickets(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    source: str | None = Query(default=None),
    batch_id: str | None = Query(default=None),
    user: dict = Depends(get_current_user),
):
    try:
        conditions = []
        params = []

        if user['role'] == 'client':
            conditions.append('client_id = %s')
            params.append(user['id'])
        elif user['role'] == 'support_team':
            conditions.append('(client_id IS NOT NULL OR assigned_to = %s)')
            params.append(user['id'])

        if source:
            if source not in {"manual", "csv"}:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid submission source.",
                )

            conditions.append("submission_source = %s")
            params.append(source)

        if batch_id:
            conditions.append("upload_batch_id = %s")
            params.append(batch_id)

        where_clause = (
            "WHERE " + " AND ".join(conditions)
            if conditions
            else ""
        )

        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:

                cursor.execute(
                    f"""
                    SELECT
                        id,
                        ticket_id,
                        ticket_title,
                        ticket_description,
                        customer_name,
                        customer_email,
                        ticket_status,
                        analysis_status,
                        priority,
                        priority_signals,
                        confirmed_priority_signals,
                        priority_status,
                        sentiment,
                        sentiment_score,
                        bart_primary_category,
                        gemini_primary_category,
                        gemini_secondary_categories,
                        confirmed_primary_category,
                        confirmed_secondary_categories,
                        classification_status,
                        confirmation_id,
                        team_recommendation,
                        ticket_summary,
                        similar_tickets,
                        accepted_resolutions,
                        client_resolution_confirmed,
                        client_resolution_feedback,
                        client_confirmed_at,
                        submission_source,
                        upload_batch_id,
                        source_row_number,
                        created_at,
                        updated_at
                    FROM submitted_tickets
                    {where_clause}
                    ORDER BY created_at DESC
                    LIMIT %s OFFSET %s
                    """,
                    (*params, limit, offset),
                )

                tickets = cursor.fetchall()

                cursor.execute(
                    f"""
                    SELECT COUNT(*) AS total
                    FROM submitted_tickets
                    {where_clause}
                    """,
                    tuple(params),
                )

                total = cursor.fetchone()["total"]

        if user["role"] == "client":
            internal_fields = {
                "analysis_status", "bart_category_score", "priority", "priority_signals",
                "confirmed_priority_signals", "priority_status",
                "sentiment", "sentiment_score", "bart_primary_category",
                "gemini_primary_category", "gemini_secondary_categories",
                "confirmed_primary_category", "confirmed_secondary_categories",
                "classification_status", "confirmation_id", "team_recommendation",
                "ticket_summary", "similar_tickets", "accepted_resolutions",
            }
            tickets = [{key: value for key, value in ticket.items() if key not in internal_fields} for ticket in tickets]

        return {
            "success": True,
            "total": total,
            "tickets": tickets,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Ticket listing failed")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve tickets.",
        )


# ============================================================
# TICKET DETAILS
# ============================================================

@router.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: str, user: dict = Depends(get_current_user)):

    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:

                cursor.execute(
                    """
                    SELECT *
                    FROM submitted_tickets
                    WHERE ticket_id = %s
                      AND (
                        %s = 'supervisor'
                        OR client_id = %s
                        OR assigned_to = %s
                        OR (%s = 'support_team' AND client_id IS NOT NULL)
                      )
                    """,
                    (ticket_id, user['role'], user['id'], user['id'], user['role']),
                )

                ticket = cursor.fetchone()

        if not ticket:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found.",
            )

        if user["role"] == "client":
            internal_fields = {
                "analysis_status", "priority", "priority_signals",
                "confirmed_priority_signals", "priority_status",
                "sentiment", "sentiment_score", "bart_primary_category",
                "gemini_primary_category", "gemini_secondary_categories",
                "confirmed_primary_category", "confirmed_secondary_categories",
                "classification_status", "confirmation_id", "team_recommendation",
                "ticket_summary", "similar_tickets", "accepted_resolutions",
            }
            ticket = {key: value for key, value in ticket.items() if key not in internal_fields}

        return {
            "success": True,
            "ticket": ticket,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Ticket retrieval failed")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve ticket.",
        )


# ============================================================
# ACCEPTED RESOLUTIONS
# ============================================================

@router.post("/tickets/{ticket_id}/accepted-resolutions")
def accept_resolution(
    ticket_id: str,
    request: AcceptedResolutionRequest,
    user: dict = Depends(require_roles('supervisor', 'support_team')),
):

    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:

                cursor.execute(
                    """
                    UPDATE submitted_tickets
                    SET accepted_resolutions =
                        CASE
                            WHEN accepted_resolutions @> %s
                            THEN accepted_resolutions
                            ELSE COALESCE(accepted_resolutions, '[]'::jsonb)
                                 || %s
                        END,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = %s
                      AND (%s = 'supervisor' OR assigned_to = %s)
                    RETURNING ticket_id, accepted_resolutions
                    """,
                    (
                        Jsonb([request.resolution]),
                        Jsonb([request.resolution]),
                        ticket_id,
                        user['role'],
                        user['id'],
                    ),
                )

                result = cursor.fetchone()

        if not result:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found.",
            )

        return {
            "success": True,
            "message": "Accepted resolution saved.",
            "ticket_id": result["ticket_id"],
            "accepted_resolutions": result["accepted_resolutions"],
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Accepted resolution could not be saved")
        raise HTTPException(
            status_code=500,
            detail="Could not save accepted resolution.",
        )


# ============================================================
# UPDATE TICKET STATUS
# ============================================================

@router.patch("/tickets/{ticket_id}/status")
def update_ticket_status(
    ticket_id: str,
    request: TicketStatusRequest,
    user: dict = Depends(require_roles('supervisor', 'support_team')),
):
    if request.status == "Resolved":
        raise HTTPException(
            status_code=400,
            detail="A ticket can be marked Resolved only after a Supervisor approves its current resolution.",
        )
    if request.status == "Closed" and user["role"] != "supervisor":
        raise HTTPException(
            status_code=403,
            detail="Only a Supervisor can close a ticket.",
        )

    if request.status == "Closed":
        try:
            with get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT 1
                        FROM ticket_resolutions resolution
                        JOIN approved_ticket_resolutions approved
                          ON approved.resolution_id = resolution.id
                        WHERE resolution.ticket_id = %s
                          AND resolution.resolution_status = 'verified'
                          AND resolution.is_current = TRUE
                        LIMIT 1
                        """,
                        (ticket_id,),
                    )
                    if not cursor.fetchone():
                        raise HTTPException(
                            status_code=409,
                            detail="A ticket can be closed only after its current resolution has Supervisor approval.",
                        )
        except HTTPException:
            raise
        except Exception:
            logger.exception("Ticket closure approval check failed")
            raise HTTPException(
                status_code=500,
                detail="Could not validate Supervisor-approved resolution before closure.",
            )

    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:

                cursor.execute(
                    """
                    UPDATE submitted_tickets
                    SET ticket_status = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = %s
                      AND (%s = 'supervisor' OR assigned_to = %s)
                    RETURNING ticket_id, ticket_status, updated_at
                    """,
                    (request.status, ticket_id, user['role'], user['id']),
                )

                result = cursor.fetchone()
                if result and request.status in {"Open", "In Progress"}:
                    cursor.execute(
                        """
                        UPDATE ticket_resolutions
                        SET is_current = FALSE
                        WHERE ticket_id = %s AND is_current = TRUE
                        """,
                        (ticket_id,),
                    )

        if not result:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found.",
            )

        return {
            "success": True,
            "ticket_id": result["ticket_id"],
            "ticket_status": result["ticket_status"],
            "updated_at": result["updated_at"],
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Ticket status update failed")
        raise HTTPException(
            status_code=500,
            detail="Could not update ticket status.",
        )


# ============================================================
# HUMAN REVIEW — CATEGORY CONFIRMATION
# ============================================================

@router.post("/tickets/{ticket_id}/confirm-classification")
def confirm_ticket_classification(
    ticket_id: str,
    request: TicketClassificationConfirmationRequest,
    user: dict = Depends(require_roles('supervisor', 'support_team')),
):

    primary = request.confirmed_primary_category
    secondary = request.confirmed_secondary_categories

    # Validate categories.
    if primary not in ALLOWED_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail="Invalid primary category.",
        )

    if any(category not in ALLOWED_CATEGORIES for category in secondary):
        raise HTTPException(
            status_code=400,
            detail="Invalid secondary category.",
        )

    if len(secondary) != len(set(secondary)):
        raise HTTPException(
            status_code=400,
            detail="Duplicate secondary categories.",
        )

    if primary in secondary:
        raise HTTPException(
            status_code=400,
            detail="Primary category cannot also be secondary.",
        )

    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:

                # Fetch and lock the existing ticket.
                cursor.execute(
                    """
                    SELECT
                        ticket_id,
                        ticket_description,
                        bart_primary_category,
                        gemini_primary_category,
                        gemini_secondary_categories
                    FROM submitted_tickets
                    WHERE ticket_id = %s
                      AND (%s = 'supervisor' OR assigned_to = %s)
                    FOR UPDATE
                    """,
                    (ticket_id, user['role'], user['id']),
                )

                ticket = cursor.fetchone()

                if not ticket:
                    raise HTTPException(
                        status_code=404,
                        detail="Ticket not found.",
                    )

                # Generate a recommendation from confirmed categories.
                team_recommendation = None
                recommendation_status = "unavailable"
                recommendation_message = (
                    "Team recommendation could not be generated."
                )

                try:
                    team_recommendation = recommend_teams(
                        primary_category=primary,
                        secondary_categories=secondary,
                        identified_issues=[],
                        ticket_description=ticket["ticket_description"],
                    )

                    recommendation_status = "available"
                    recommendation_message = (
                        "Team recommendation generated successfully."
                    )

                except Exception as exc:
                    logger.exception(
                        "Team recommendation after category confirmation failed."
                    )

                    status_code = getattr(exc, "code", None)

                    if status_code in TEMPORARY_GEMINI_ERROR_CODES:
                        recommendation_status = "temporarily_unavailable"
                        recommendation_message = (
                            "The AI model is temporarily unable to process "
                            "the team recommendation. Your category "
                            "confirmation has been saved successfully. "
                            "Please try again later."
                        )
                    else:
                        recommendation_status = "failed"
                        recommendation_message = (
                            "Your category confirmation was saved "
                            "successfully, but the team recommendation "
                            "could not be generated."
                        )

                # Save the human confirmation record.
                cursor.execute(
                    """
                    INSERT INTO classification_confirmations (
                        ticket_description,
                        bart_primary_category,
                        gemini_primary_category,
                        gemini_secondary_categories,
                        identified_issues,
                        confirmed_primary_category,
                        confirmed_secondary_categories
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id, created_at
                    """,
                    (
                        ticket["ticket_description"],
                        ticket["bart_primary_category"],
                        ticket["gemini_primary_category"],
                        Jsonb(ticket["gemini_secondary_categories"] or []),
                        Jsonb([]),
                        primary,
                        Jsonb(secondary),
                    ),
                )

                confirmation = cursor.fetchone()

                # Update the existing submitted ticket.
                cursor.execute(
                    """
                    UPDATE submitted_tickets
                    SET confirmed_primary_category = %s,
                        confirmed_secondary_categories = %s,
                        confirmation_id = %s,
                        classification_status = 'confirmed',
                        team_recommendation = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = %s
                    """,
                    (
                        primary,
                        Jsonb(secondary),
                        confirmation["id"],
                        (
                            Jsonb(team_recommendation)
                            if team_recommendation is not None
                            else None
                        ),
                        ticket_id,
                    ),
                )

        return {
            "success": True,
            "message": "Category confirmation saved successfully.",
            "ticket_id": ticket_id,
            "confirmation_id": confirmation["id"],
            "confirmed_primary_category": primary,
            "confirmed_secondary_categories": secondary,
            "team_recommendation": team_recommendation,
            "team_recommendation_status": recommendation_status,
            "team_recommendation_message": recommendation_message,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Ticket category confirmation failed")
        raise HTTPException(
            status_code=500,
            detail="Could not save category confirmation.",
        )


# ============================================================
# HUMAN REVIEW — PRIORITY CONFIRMATION
# ============================================================

@router.post("/tickets/{ticket_id}/confirm-priority")
def confirm_ticket_priority(
    ticket_id: str,
    request: TicketPriorityConfirmationRequest,
    user: dict = Depends(require_roles('supervisor', 'support_team')),
):

    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:

                # Fetch and lock the existing ticket.
                cursor.execute(
                    """
                    SELECT
                        ticket_id,
                        confirmed_primary_category,
                        gemini_primary_category,
                        bart_primary_category
                    FROM submitted_tickets
                    WHERE ticket_id = %s
                      AND (%s = 'supervisor' OR assigned_to = %s)
                    FOR UPDATE
                    """,
                    (ticket_id, user['role'], user['id']),
                )

                ticket = cursor.fetchone()

                if not ticket:
                    raise HTTPException(
                        status_code=404,
                        detail="Ticket not found.",
                    )

                # Use the best available category.
                category = (
                    ticket["confirmed_primary_category"]
                    or ticket["gemini_primary_category"]
                    or ticket["bart_primary_category"]
                )

                # Validate signals and recalculate priority.
                result = determine_priority(
                    signals=request.signals,
                    category=category,
                )

                # Persist human-confirmed signals and priority.
                cursor.execute(
                    """
                    UPDATE submitted_tickets
                    SET confirmed_priority_signals = %s,
                        priority = %s,
                        priority_status = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = %s
                    """,
                    (
                        Jsonb(request.signals),
                        result["priority"],
                        result["status"],
                        ticket_id,
                    ),
                )

        return {
            "success": True,
            "message": "Priority confirmation saved.",
            "ticket_id": ticket_id,
            "confirmed_signals": request.signals,
            **result,
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        logger.exception("Ticket priority confirmation failed")
        raise HTTPException(
            status_code=500,
            detail="Could not save priority confirmation.",
        )


class TicketAssignmentRequest(BaseModel):
    assigned_to: int | None = Field(default=None, ge=1)


@router.patch("/tickets/{ticket_id}/assign")
def assign_ticket(
    ticket_id: str,
    request: TicketAssignmentRequest,
    user: dict = Depends(require_roles("supervisor")),
):
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                if request.assigned_to is not None:
                    cursor.execute(
                        "SELECT id FROM users WHERE id = %s AND role = 'support_team' AND is_active = TRUE",
                        (request.assigned_to,),
                    )
                    if not cursor.fetchone():
                        raise HTTPException(status_code=400, detail="Select an active Support Team account.")
                cursor.execute(
                    """
                    UPDATE submitted_tickets
                    SET assigned_to = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = %s
                    RETURNING ticket_id, assigned_to, updated_at
                    """,
                    (request.assigned_to, ticket_id),
                )
                result = cursor.fetchone()
        if not result:
            raise HTTPException(status_code=404, detail="Ticket not found.")
        return {"success": True, "ticket": result}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Ticket assignment failed")
        raise HTTPException(status_code=500, detail="Could not assign ticket.")
