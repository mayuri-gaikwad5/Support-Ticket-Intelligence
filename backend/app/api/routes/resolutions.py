import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from psycopg.rows import dict_row

from ai_engine.database.connection import get_connection
from backend.app.core.security import get_current_user, require_roles
from ai_engine.knowledge_base.retriever import load_model
from ai_engine.knowledge_base.text_chunker import split_text_into_chunks

logger = logging.getLogger(__name__)
router = APIRouter()


class HistoricalResolutionFeedbackRequest(BaseModel):
    source_issue_id: str = Field(min_length=1, max_length=100)
    source_ticket_id: str | None = Field(default=None, max_length=100)
    source_resolution_id: int | None = Field(default=None, ge=1)
    decision: Literal["accepted", "declined"]
    decision_reason: str | None = Field(default=None, max_length=2000)


@router.get("/tickets/{ticket_id}/resolution-feedback")
def list_historical_resolution_feedback(
    ticket_id: str,
    user: dict = Depends(require_roles("support_team", "supervisor")),
):
    _ticket_scope(ticket_id, user)

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT source_issue_id, source_ticket_id, source_resolution_id,
                       decision, decision_reason, acted_by, updated_at
                FROM ticket_resolution_feedback
                WHERE ticket_id = %s
                ORDER BY updated_at DESC
                """,
                (ticket_id,),
            )
            return {"success": True, "feedback": cursor.fetchall()}


@router.post("/tickets/{ticket_id}/resolution-feedback")
def record_historical_resolution_feedback(
    ticket_id: str,
    request: HistoricalResolutionFeedbackRequest,
    user: dict = Depends(require_roles("support_team", "supervisor")),
):
    if request.source_ticket_id == ticket_id:
        raise HTTPException(status_code=400, detail="A ticket cannot use its own resolution as historical guidance.")

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT ticket_id FROM submitted_tickets
                WHERE ticket_id = %s
                  AND (%s = 'supervisor' OR assigned_to = %s)
                FOR UPDATE
                """,
                (ticket_id, user["role"], user["id"]),
            )
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Ticket not found.")

            is_ticket_resolution = request.source_issue_id.startswith("RES-")
            if is_ticket_resolution and request.source_resolution_id is None:
                raise HTTPException(
                    status_code=400,
                    detail="Approved ticket-resolution recommendations require source ticket and resolution identifiers.",
                )
            if bool(request.source_ticket_id) != bool(request.source_resolution_id):
                raise HTTPException(
                    status_code=400,
                    detail="Source ticket and source resolution identifiers must be provided together.",
                )
            if request.source_resolution_id is not None and not is_ticket_resolution:
                raise HTTPException(
                    status_code=400,
                    detail="Source identifiers are valid only for approved ticket-resolution recommendations.",
                )

            if request.source_resolution_id is None:
                cursor.execute(
                    "SELECT 1 FROM knowledge_base WHERE issue_id = %s LIMIT 1",
                    (request.source_issue_id,),
                )
                if not cursor.fetchone():
                    raise HTTPException(
                        status_code=400,
                        detail="The curated Knowledge Base issue does not exist.",
                    )

            if request.source_resolution_id is not None:
                cursor.execute(
                    """
                    SELECT 1
                    FROM approved_ticket_resolutions approved
                    JOIN ticket_resolutions resolution
                      ON resolution.id = approved.resolution_id
                    WHERE approved.resolution_id = %s
                      AND approved.source_ticket_id = %s
                      AND ('RES-' || approved.id::text) = %s
                      AND resolution.resolution_status = 'verified'
                    """,
                    (
                        request.source_resolution_id,
                        request.source_ticket_id,
                        request.source_issue_id,
                    ),
                )
                if not cursor.fetchone():
                    raise HTTPException(
                        status_code=400,
                        detail="Source resolution is not an approved historical recommendation.",
                    )

            cursor.execute(
                """
                INSERT INTO ticket_resolution_feedback (
                    ticket_id, source_issue_id, source_ticket_id,
                    source_resolution_id, decision, decision_reason, acted_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (ticket_id, source_issue_id)
                DO UPDATE SET
                    source_ticket_id = EXCLUDED.source_ticket_id,
                    source_resolution_id = EXCLUDED.source_resolution_id,
                    decision = EXCLUDED.decision,
                    decision_reason = EXCLUDED.decision_reason,
                    acted_by = EXCLUDED.acted_by,
                    updated_at = CURRENT_TIMESTAMP
                RETURNING id, ticket_id, source_issue_id, source_ticket_id,
                          source_resolution_id, decision, decision_reason, acted_by, updated_at
                """,
                (ticket_id, request.source_issue_id, request.source_ticket_id,
                 request.source_resolution_id, request.decision,
                 request.decision_reason, user["id"]),
            )
            feedback = cursor.fetchone()

    return {"success": True, "feedback": feedback}


class ResolutionAttemptRequest(BaseModel):
    root_cause: str = Field(min_length=3, max_length=5000)
    resolution_steps: str = Field(min_length=3, max_length=10000)


class VerificationRequest(BaseModel):
    verification_notes: str = Field(min_length=3, max_length=5000)


class KnowledgeDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    rejection_reason: str | None = Field(default=None, max_length=2000)


def _ticket_scope(ticket_id: str, user: dict):
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT ticket_id, ticket_title, ticket_description,
                       client_id, assigned_to
                FROM submitted_tickets
                WHERE ticket_id = %s
                  AND (
                      %s = 'supervisor'
                      OR assigned_to = %s
                      OR (
                          %s = 'support_team'
                          AND client_id IS NOT NULL
                          AND assigned_to IS NULL
                      )
                  )
                """,
                (ticket_id, user["role"], user["id"], user["role"]),
            )
            ticket = cursor.fetchone()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    return ticket


@router.get("/tickets/{ticket_id}/resolutions")
def list_resolutions(
    ticket_id: str,
    user: dict = Depends(get_current_user),
):
    client_only = user["role"] == "client"
    if client_only:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute("SELECT ticket_id FROM submitted_tickets WHERE ticket_id = %s AND client_id = %s", (ticket_id, user["id"]))
                if not cursor.fetchone():
                    raise HTTPException(status_code=404, detail="Ticket not found.")
    else:
        _ticket_scope(ticket_id, user)
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT r.*, r.resolution_status AS status,
                       creator.name AS created_by_name,
                       verifier.name AS verified_by_name,
                       candidate.id AS knowledge_candidate_id,
                       candidate.approval_status AS knowledge_approval_status,
                       candidate.review_notes AS supervisor_review_notes
                FROM ticket_resolutions r
                LEFT JOIN users creator ON creator.id = r.created_by
                LEFT JOIN users verifier ON verifier.id = r.verified_by
                LEFT JOIN resolved_ticket_knowledge candidate
                    ON candidate.resolution_id = r.id
                WHERE r.ticket_id = %s
                  AND (%s = FALSE OR (r.resolution_status = 'verified' AND r.is_current = TRUE))
                ORDER BY r.attempt_number
                """,
                (ticket_id, client_only),
            )
            return {"success": True, "resolutions": cursor.fetchall()}


@router.post("/tickets/{ticket_id}/resolutions", status_code=201)
def add_resolution(
    ticket_id: str,
    request: ResolutionAttemptRequest,
    user: dict = Depends(require_roles("support_team")),
):
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT ticket_id FROM submitted_tickets
                WHERE ticket_id = %s
                  AND (%s = 'supervisor' OR assigned_to = %s)
                FOR UPDATE
                """,
                (ticket_id, user["role"], user["id"]),
            )
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Ticket not found.")
            cursor.execute(
                """
                SELECT r.id
                FROM ticket_resolutions r
                LEFT JOIN resolved_ticket_knowledge k ON k.resolution_id = r.id
                WHERE r.ticket_id = %s
                  AND (
                      r.is_current = TRUE
                      OR k.approval_status = 'pending'
                  )
                LIMIT 1
                """,
                (ticket_id,),
            )
            if cursor.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail="The ticket already has a current resolution or a pending Supervisor review. Wait for the review decision before recording another attempt.",
                )
            cursor.execute(
                "SELECT COALESCE(MAX(attempt_number), 0) + 1 AS next_attempt "
                "FROM ticket_resolutions WHERE ticket_id = %s",
                (ticket_id,),
            )
            attempt = cursor.fetchone()["next_attempt"]
            cursor.execute(
                """
                INSERT INTO ticket_resolutions
                    (ticket_id, attempt_number, root_cause, resolution_steps,
                     resolution_status, created_by)
                VALUES (%s, %s, %s, %s, 'attempted', %s)
                RETURNING *, resolution_status AS status
                """,
                (ticket_id, attempt, request.root_cause,
                 request.resolution_steps, user["id"]),
            )
            return {"success": True, "resolution": cursor.fetchone()}


class UnsuccessfulResolutionRequest(BaseModel):
    notes: str = Field(min_length=3, max_length=5000)


@router.post("/tickets/{ticket_id}/resolutions/{resolution_id}/unsuccessful")
def mark_resolution_unsuccessful(
    ticket_id: str,
    resolution_id: int,
    request: UnsuccessfulResolutionRequest,
    user: dict = Depends(require_roles("support_team")),
):
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT ticket_id FROM submitted_tickets
                WHERE ticket_id = %s AND assigned_to = %s
                FOR UPDATE
                """,
                (ticket_id, user["id"]),
            )
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Ticket not found.")
            cursor.execute(
                """
                UPDATE ticket_resolutions
                SET resolution_status = 'unsuccessful', verification_notes = %s,
                    is_current = FALSE
                WHERE id = %s AND ticket_id = %s
                  AND resolution_status = 'attempted'
                  AND NOT EXISTS (
                      SELECT 1 FROM resolved_ticket_knowledge
                      WHERE resolution_id = ticket_resolutions.id
                        AND approval_status = 'pending'
                  )
                RETURNING *, resolution_status AS status
                """,
                (request.notes, resolution_id, ticket_id),
            )
            resolution = cursor.fetchone()
            if not resolution:
                raise HTTPException(
                    status_code=409,
                    detail="Resolution attempt not found or is no longer pending.",
                )
    return {"success": True, "resolution": resolution}


@router.post("/tickets/{ticket_id}/resolutions/{resolution_id}/verify")
def verify_resolution(
    ticket_id: str,
    resolution_id: int,
    request: VerificationRequest,
    user: dict = Depends(require_roles("support_team")),
):
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT ticket_id, ticket_title, ticket_description FROM submitted_tickets
                WHERE ticket_id = %s AND assigned_to = %s
                FOR UPDATE
                """,
                (ticket_id, user["id"]),
            )
            ticket = cursor.fetchone()
            if not ticket:
                raise HTTPException(status_code=404, detail="Ticket not found.")
            cursor.execute(
                """
                SELECT r.id
                FROM ticket_resolutions r
                LEFT JOIN resolved_ticket_knowledge k ON k.resolution_id = r.id
                WHERE r.ticket_id = %s
                  AND (r.is_current = TRUE OR k.approval_status = 'pending')
                LIMIT 1
                """,
                (ticket_id,),
            )
            if cursor.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail="This ticket already has a verified final resolution.",
                )
            cursor.execute(
                """
                UPDATE ticket_resolutions
                SET verification_notes = %s
                WHERE id = %s AND ticket_id = %s
                  AND resolution_status = 'attempted'
                  AND NOT EXISTS (
                      SELECT 1 FROM resolved_ticket_knowledge
                      WHERE resolution_id = ticket_resolutions.id
                  )
                RETURNING *, resolution_status AS status
                """,
                (request.verification_notes, resolution_id, ticket_id),
            )
            resolution = cursor.fetchone()
            if not resolution:
                raise HTTPException(
                    status_code=409,
                    detail="Resolution not found or already verified.",
                )
            # Ticket remains open/in progress until a Supervisor approves.
            searchable = (
                f"Ticket ID: {ticket_id}\n"
                f"Title: {ticket['ticket_title']}\n"
                f"Description: {ticket['ticket_description']}\n"
                f"Root cause: {resolution['root_cause']}\n"
                f"Resolution: {resolution['resolution_steps']}\n"
                f"Verification: {request.verification_notes}"
            )
            # Generate the embedding only after Supervisor approval.
            embedding_vector = None
            cursor.execute(
                """
                INSERT INTO resolved_ticket_knowledge
                    (resolution_id, searchable_text, embedding, approval_status)
                VALUES (%s, %s, %s::vector, 'pending')
                ON CONFLICT (resolution_id) DO NOTHING
                RETURNING id
                """,
                (resolution_id, searchable, embedding_vector),
            )
            candidate = cursor.fetchone()
    return {
        "success": True,
        "resolution": resolution,
        "knowledge_candidate_id": candidate["id"] if candidate else None,
        "knowledge_status": "pending_supervisor_approval",
    }


@router.get("/knowledge-candidates")
def list_knowledge_candidates(
    user: dict = Depends(require_roles("supervisor")),
):
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT k.*, r.ticket_id, r.root_cause, r.resolution_steps
                FROM resolved_ticket_knowledge k
                JOIN ticket_resolutions r ON r.id = k.resolution_id
                WHERE k.approval_status = 'pending'
                ORDER BY k.created_at
                """
            )
            return {"success": True, "candidates": cursor.fetchall()}


@router.post("/knowledge-candidates/{candidate_id}/decision")
def decide_knowledge_candidate(
    candidate_id: int,
    request: KnowledgeDecisionRequest,
    user: dict = Depends(require_roles("supervisor")),
):
    if request.decision not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Decision must be approved or rejected.")
    if request.decision == "rejected" and not (request.rejection_reason or "").strip():
        raise HTTPException(status_code=400, detail="A rejection reason is required.")
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT id, searchable_text, embedding
                FROM resolved_ticket_knowledge
                WHERE id = %s AND approval_status = 'pending'
                FOR UPDATE
                """,
                (candidate_id,),
            )
            pending = cursor.fetchone()
            if not pending:
                raise HTTPException(status_code=404, detail="Pending knowledge candidate not found.")

            embedding_vector = None
            chunk_records = []
            if request.decision == "approved":
                try:
                    model = load_model()
                    chunks = split_text_into_chunks(
                        pending["searchable_text"],
                        model.tokenizer,
                        chunk_size=180,
                        overlap=30,
                    )
                    vectors = model.encode(
                        chunks,
                        convert_to_numpy=True,
                        normalize_embeddings=True,
                    )
                    chunk_records = [
                        (index, chunk, vector.tolist())
                        for index, (chunk, vector) in enumerate(zip(chunks, vectors))
                    ]
                    first_vector = chunk_records[0][2]
                    embedding_vector = "[" + ",".join(map(str, first_vector)) + "]"
                except Exception:
                    logger.exception("Could not generate resolution chunk embeddings before approval")
                    raise HTTPException(
                        status_code=503,
                        detail="Knowledge embedding is unavailable. Please retry approval later.",
                    )

            cursor.execute(
                """
                UPDATE resolved_ticket_knowledge
                SET approval_status = %s, reviewed_by = %s,
                    reviewed_at = CURRENT_TIMESTAMP, review_notes = %s,
                    embedding = COALESCE(%s::vector, embedding)
                WHERE id = %s AND approval_status = 'pending'
                RETURNING id, approval_status, reviewed_by, reviewed_at
                """,
                (request.decision, user["id"], request.rejection_reason,
                 embedding_vector, candidate_id),
            )
            candidate = cursor.fetchone()
            if request.decision == "approved":
                cursor.execute(
                    """
                    SELECT r.id, r.ticket_id, r.root_cause, r.resolution_steps,
                           r.verification_notes
                    FROM ticket_resolutions r
                    JOIN resolved_ticket_knowledge k ON k.resolution_id = r.id
                    WHERE k.id = %s
                    FOR UPDATE OF r
                    """,
                    (candidate_id,),
                )
                resolution = cursor.fetchone()
                if not resolution:
                    raise HTTPException(status_code=409, detail="Resolution record is unavailable.")
                cursor.execute(
                    """
                    SELECT 1
                    FROM ticket_resolutions
                    WHERE ticket_id = %s
                      AND is_current = TRUE
                      AND id <> %s
                    LIMIT 1
                    """,
                    (resolution["ticket_id"], resolution["id"]),
                )
                if cursor.fetchone():
                    raise HTTPException(
                        status_code=409,
                        detail="Another approved resolution is already current for this ticket.",
                    )
                cursor.execute(
                    """
                    INSERT INTO approved_ticket_resolutions
                        (resolution_id, source_ticket_id, searchable_text, embedding, approved_by)
                    VALUES (%s, %s, %s, %s::vector, %s)
                    ON CONFLICT (resolution_id) DO NOTHING
                    RETURNING id
                    """,
                    (resolution["id"], resolution["ticket_id"],
                     pending["searchable_text"], embedding_vector, user["id"]),
                )
                approved_parent = cursor.fetchone()
                if approved_parent:
                    for chunk_index, chunk_text, chunk_vector in chunk_records:
                        vector_value = "[" + ",".join(map(str, chunk_vector)) + "]"
                        cursor.execute(
                            """
                            INSERT INTO approved_ticket_resolution_chunks
                                (approved_resolution_id, chunk_index, chunk_text, embedding)
                            VALUES (%s, %s, %s, %s::vector)
                            ON CONFLICT (approved_resolution_id, chunk_index) DO NOTHING
                            """,
                            (approved_parent["id"], chunk_index, chunk_text, vector_value),
                        )
                cursor.execute(
                    """
                    UPDATE ticket_resolutions
                    SET resolution_status = 'verified',
                        verified_by = %s,
                        verified_at = CURRENT_TIMESTAMP,
                        is_current = TRUE
                    WHERE id = %s
                      AND resolution_status = 'attempted'
                      AND is_current = FALSE
                    RETURNING id
                    """,
                    (user["id"], resolution["id"]),
                )
                approved_resolution = cursor.fetchone()
                if not approved_resolution:
                    raise HTTPException(
                        status_code=409,
                        detail="This resolution is no longer eligible for approval.",
                    )
                cursor.execute(
                    """
                    UPDATE submitted_tickets
                    SET ticket_status = 'Resolved',
                        client_resolution_confirmed = NULL,
                        client_resolution_feedback = NULL,
                        client_confirmed_at = NULL,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = %s
                    """,
                    (resolution["ticket_id"],),
                )
            else:
                cursor.execute(
                    """
                    UPDATE ticket_resolutions
                    SET resolution_status = 'unsuccessful',
                        verified_by = NULL,
                        verified_at = NULL,
                        is_current = FALSE
                    WHERE id = (
                        SELECT resolution_id FROM resolved_ticket_knowledge WHERE id = %s
                    ) AND resolution_status = 'attempted'
                    """,
                    (candidate_id,),
                )
    return {
        "success": True,
        "candidate": candidate,
        "rejection_reason": request.rejection_reason if request.decision == "rejected" else None,
        "message": (
            "Candidate approved and added to the separate approved ticket-resolution retrieval corpus."
            if request.decision == "approved"
            else "Candidate rejected."
        ),
    }


class ClientResolutionFeedbackRequest(BaseModel):
    resolved: bool
    feedback: str = Field(default="", max_length=3000)


@router.post("/tickets/{ticket_id}/client-resolution-feedback")
def client_resolution_feedback(
    ticket_id: str,
    request: ClientResolutionFeedbackRequest,
    user: dict = Depends(require_roles("client")),
):
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                UPDATE submitted_tickets
                SET client_resolution_confirmed = %s,
                    client_resolution_feedback = %s,
                    client_confirmed_at = CURRENT_TIMESTAMP,
                    ticket_status = CASE WHEN %s = FALSE THEN 'In Progress' ELSE ticket_status END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE ticket_id = %s AND client_id = %s
                  AND ticket_status = 'Resolved'
                RETURNING ticket_id, client_resolution_confirmed, client_confirmed_at
                """,
                (request.resolved, request.feedback, request.resolved, ticket_id, user["id"]),
            )
            result = cursor.fetchone()
            if result and not request.resolved:
                cursor.execute(
                    """
                    UPDATE ticket_resolutions
                    SET is_current = FALSE
                    WHERE ticket_id = %s AND is_current = TRUE
                    """,
                    (ticket_id,),
                )
            if not result:
                raise HTTPException(status_code=404, detail="Ticket not found.")
    return {"success": True, "confirmation": result}
