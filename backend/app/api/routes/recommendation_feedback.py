
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ai_engine.database.connection import get_connection


router = APIRouter()


class RecommendationFeedbackRequest(BaseModel):
    issue_id: str = Field(min_length=1, max_length=20)
    ticket_description: str = Field(min_length=5, max_length=5000)
    decision: Literal["accepted", "rejected"]
    similarity_score: float = Field(ge=0, le=1)


@router.post("/knowledge-base/feedback")
def submit_recommendation_feedback(
    request: RecommendationFeedbackRequest
):
    try:
        with get_connection() as conn:
            result = conn.execute(
                """
                INSERT INTO recommendation_feedback (
                    issue_id,
                    ticket_description,
                    decision,
                    similarity_score
                )
                VALUES (%s, %s, %s, %s)
                RETURNING id, created_at
                """,
                (
                    request.issue_id,
                    request.ticket_description,
                    request.decision,
                    request.similarity_score,
                ),
            ).fetchone()

        return {
            "success": True,
            "message": "Recommendation feedback saved.",
            "feedback_id": result[0],
            "created_at": result[1],
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not save recommendation feedback."
        )
