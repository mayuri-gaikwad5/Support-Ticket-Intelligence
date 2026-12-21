import logging

from fastapi import APIRouter, Depends
from backend.app.core.security import require_roles
from backend.app.services.ticket_service import analyze_existing_ticket

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/tickets/{ticket_id}/analyze")
def run_existing_ticket_analysis(
    ticket_id: str,
    user: dict = Depends(require_roles("support_team")),
):
    return analyze_existing_ticket(ticket_id, user["id"])
