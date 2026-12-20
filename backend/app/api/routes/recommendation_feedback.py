from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ai_engine.database.connection import get_connection
from backend.app.core.security import get_current_user, require_roles


router = APIRouter()


class RecommendationFeedbackRequest(BaseModel):
    issue_id: str = Field(min_length=1, max_length=20)
    ticket_description: str = Field(min_length=5, max_length=5000)
    decision: Literal["accepted", "rejected"]
    similarity_score: float = Field(ge=0, le=1)
    ticket_id: str | None = Field(default=None, max_length=100)
    rejection_reason: str | None = Field(default=None, max_length=2000)


@router.post("/knowledge-base/feedback")
def submit_recommendation_feedback(
    request: RecommendationFeedbackRequest,
    user: dict = Depends(require_roles("supervisor", "support_team")),
):
    if request.decision == "rejected" and not (request.rejection_reason or "").strip():
        raise HTTPException(status_code=400, detail="A rejection reason is required.")

    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                if request.ticket_id:
                    cursor.execute(
                        """
                        SELECT 1 FROM submitted_tickets
                        WHERE ticket_id = %s
                          AND (%s = 'supervisor' OR assigned_to = %s)
                        """,
                        (request.ticket_id, user["role"], user["id"]),
                    )
                    if not cursor.fetchone():
                        raise HTTPException(status_code=404, detail="Ticket not found.")

                cursor.execute(
                    """
                    INSERT INTO recommendation_feedback (
                        issue_id, ticket_description, decision, similarity_score,
                        ticket_id, rejection_reason, acted_by
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id, created_at
                    """,
                    (
                        request.issue_id,
                        request.ticket_description,
                        request.decision,
                        request.similarity_score,
                        request.ticket_id,
                        request.rejection_reason,
                        user["id"],
                    ),
                )
                result = cursor.fetchone()

        return {
            "success": True,
            "message": "Recommendation feedback saved.",
            "feedback_id": result[0],
            "created_at": result[1],
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not save recommendation feedback."
        )
