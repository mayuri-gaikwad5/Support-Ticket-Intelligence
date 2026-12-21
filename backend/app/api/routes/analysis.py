
from fastapi import APIRouter, HTTPException, Depends
from backend.app.core.security import require_roles
from pydantic import BaseModel, Field

from ai_engine.classification.category_classifier import classify_ticket

router = APIRouter()


class CategoryAnalysisRequest(BaseModel):
    description: str = Field(min_length=5, max_length=5000)


@router.post("/classify-category")
def classify_category(request: CategoryAnalysisRequest, user: dict = Depends(require_roles('supervisor', 'support_team'))):
    try:
        result = classify_ticket(request.description)

        return {
            "success": True,
            **result
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Category classification failed."
        )
