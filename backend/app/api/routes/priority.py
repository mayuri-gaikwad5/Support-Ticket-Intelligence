
import logging

from fastapi import APIRouter, HTTPException, Depends
from backend.app.core.security import require_roles, require_roles
from pydantic import BaseModel, Field
from google.genai.errors import ServerError

from ai_engine.priority.gemini_extractor import extract_impact_signals
from ai_engine.priority.priority_engine import determine_priority


logger = logging.getLogger(__name__)

router = APIRouter()


class PriorityAnalysisRequest(BaseModel):
    description: str = Field(min_length=5, max_length=5000)
    category: str | None = None


class PriorityConfirmationRequest(BaseModel):
    signals: dict
    category: str | None = None


@router.post("/analyze-priority")
def analyze_ticket_priority(request: PriorityAnalysisRequest, user: dict = Depends(require_roles('supervisor', 'support_team'))):
    try:
        signals = extract_impact_signals(request.description)

        result = determine_priority(
            signals=signals,
            category=request.category,
        )

        return {
            "success": True,
            "signals": signals,
            **result,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except ServerError:
        logger.exception("Gemini service temporarily unavailable")
        raise HTTPException(
            status_code=503,
            detail="Gemini is temporarily unavailable. Please try priority analysis again shortly.",
        )

    except RuntimeError:
        logger.exception("Priority analysis service unavailable")
        raise HTTPException(
            status_code=503,
            detail="Priority analysis service is currently unavailable.",
        )

    except Exception:
        logger.exception("Priority analysis failed")
        raise HTTPException(
            status_code=500,
            detail="Priority analysis failed.",
        )


@router.post("/confirm-priority")
def confirm_ticket_priority(request: PriorityConfirmationRequest, user: dict = Depends(require_roles('supervisor', 'support_team'))):
    try:
        result = determine_priority(
            signals=request.signals,
            category=request.category,
        )

        return {
            "success": True,
            "confirmed_signals": request.signals,
            **result,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        logger.exception("Priority confirmation failed")
        raise HTTPException(
            status_code=500,
            detail="Priority confirmation failed.",
        )
