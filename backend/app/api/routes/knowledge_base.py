from fastapi import APIRouter, HTTPException, Depends
from backend.app.core.security import require_roles
from pydantic import BaseModel, Field

from ai_engine.knowledge_base.pipeline import analyze_knowledge_base_ticket


router = APIRouter()


class KnowledgeBaseRequest(BaseModel):
    description: str = Field(min_length=5, max_length=5000)
    top_k: int = Field(default=5, ge=1, le=10)


@router.post("/knowledge-base/recommend")
def recommend_knowledge_base_issue(request: KnowledgeBaseRequest, user: dict = Depends(require_roles('supervisor', 'support_team'))):
    try:
        return analyze_knowledge_base_ticket(
            description=request.description,
            top_k=request.top_k
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Knowledge-base analysis failed."
        )
