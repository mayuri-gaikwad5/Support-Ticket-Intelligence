
from fastapi import APIRouter, HTTPException, Depends
from backend.app.core.security import get_current_user
from pydantic import BaseModel, Field

from ai_engine.sentiment.sentiment_analyzer import analyze_sentiment

router = APIRouter()


class SentimentAnalysisRequest(BaseModel):
    description: str = Field(min_length=5, max_length=5000)


@router.post("/analyze-sentiment")
def analyze_ticket_sentiment(request: SentimentAnalysisRequest, user: dict = Depends(get_current_user)):
    try:
        result = analyze_sentiment(request.description)

        return {
            "success": True,
            **result
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Sentiment analysis failed."
        )
