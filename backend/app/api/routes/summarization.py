
from fastapi import APIRouter, HTTPException, Depends
from backend.app.core.security import require_roles
from pydantic import BaseModel, Field

from ai_engine.summarization.ticket_summarizer import summarize_ticket


router = APIRouter()


class TicketSummaryRequest(BaseModel):
    description: str = Field(min_length=5, max_length=5000)
    primary_category: str | None = None
    secondary_categories: list[str] = Field(default_factory=list)
    identified_issues: list[dict] = Field(default_factory=list)


@router.post("/summarize-ticket")
def generate_ticket_summary(request: TicketSummaryRequest, user: dict = Depends(require_roles('supervisor', 'support_team'))):
    try:
        return summarize_ticket(
            ticket_description=request.description,
            primary_category=request.primary_category,
            secondary_categories=request.secondary_categories,
            identified_issues=request.identified_issues,
        )

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Ticket summarization failed.",
        )
