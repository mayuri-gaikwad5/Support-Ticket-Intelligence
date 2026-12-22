
import json

from fastapi import APIRouter, HTTPException, Depends
from backend.app.core.security import require_roles
from pydantic import BaseModel, Field

from ai_engine.database.connection import get_connection
from ai_engine.classification.category_store import get_categories
from ai_engine.team_recommendation.team_recommender import recommend_teams


router = APIRouter()


class ClassificationConfirmationRequest(BaseModel):
    ticket_description: str = Field(min_length=5, max_length=5000)
    bart_primary_category: str = Field(min_length=1, max_length=100)
    gemini_primary_category: str = Field(min_length=1, max_length=100)
    gemini_secondary_categories: list[str] = Field(default_factory=list)
    identified_issues: list[dict] = Field(default_factory=list)
    confirmed_primary_category: str = Field(min_length=1, max_length=100)
    confirmed_secondary_categories: list[str] = Field(default_factory=list)


@router.post("/classification/confirm")
def confirm_classification(request: ClassificationConfirmationRequest, user: dict = Depends(require_roles('supervisor', 'support_team'))):

    try:
        allowed_categories = set(get_categories())
    except Exception:
        raise HTTPException(status_code=503, detail='Classification categories are unavailable.')

    categories = [
        request.bart_primary_category,
        request.gemini_primary_category,
        request.confirmed_primary_category,
        *request.gemini_secondary_categories,
        *request.confirmed_secondary_categories,
    ]

    if any(category not in allowed_categories for category in categories):
        raise HTTPException(status_code=400, detail="Invalid category.")

    if len(request.confirmed_secondary_categories) != len(
        set(request.confirmed_secondary_categories)
    ):
        raise HTTPException(
            status_code=400,
            detail="Duplicate secondary categories."
        )

    if request.confirmed_primary_category in request.confirmed_secondary_categories:
        raise HTTPException(
            status_code=400,
            detail="Primary category cannot also be secondary."
        )

    # Generate a fresh recommendation using human-confirmed categories.
    team_recommendation = None
    team_recommendation_status = "unavailable"

    try:
        team_recommendation = recommend_teams(
            primary_category=request.confirmed_primary_category,
            secondary_categories=request.confirmed_secondary_categories,
            identified_issues=[],
            ticket_description=request.ticket_description,
        )
        team_recommendation_status = "available"

    except Exception:
        team_recommendation_status = "unavailable"

    try:
        with get_connection() as conn:
            result = conn.execute(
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
                    request.ticket_description,
                    request.bart_primary_category,
                    request.gemini_primary_category,
                    json.dumps(request.gemini_secondary_categories),
                    json.dumps(request.identified_issues),
                    request.confirmed_primary_category,
                    json.dumps(request.confirmed_secondary_categories),
                ),
            ).fetchone()

        return {
            "success": True,
            "message": "Classification confirmation saved.",
            "confirmation_id": result[0],
            "created_at": result[1],
            "team_recommendation": team_recommendation,
            "team_recommendation_status": team_recommendation_status,
            "recommendation_status": "confirmed",
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not save classification confirmation."
        )
