
import csv
import io
import json
import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from psycopg.rows import dict_row

from ai_engine.database.connection import get_connection
from backend.app.schemas.ticket import TicketSubmissionRequest
from backend.app.services.ticket_service import process_ticket
from backend.app.core.security import require_roles


logger = logging.getLogger(__name__)

router = APIRouter()

MAX_CSV_SIZE = 5 * 1024 * 1024
MAX_CSV_ROWS = 100

REQUIRED_CSV_COLUMNS = {
    "title",
    "description",
    "customer_name",
    "customer_email",
}


@router.post("/tickets/bulk-upload")
def bulk_upload_tickets(
    file: UploadFile = File(...),
    user: dict = Depends(require_roles('support_team')),
):

    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a CSV file.",
        )

    try:
        content = file.file.read(MAX_CSV_SIZE + 1)

        if len(content) > MAX_CSV_SIZE:
            raise HTTPException(
                status_code=413,
                detail="CSV file exceeds the 5 MB limit.",
            )

        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))

        if not reader.fieldnames:
            raise HTTPException(
                status_code=400,
                detail="CSV file has no header row.",
            )

        headers = {
            (header or "").strip().lower()
            for header in reader.fieldnames
        }

        missing_columns = REQUIRED_CSV_COLUMNS - headers

        if missing_columns:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "CSV is missing required columns.",
                    "missing_columns": sorted(missing_columns),
                    "required_columns": sorted(REQUIRED_CSV_COLUMNS),
                },
            )

        rows = list(reader)

        if not rows:
            raise HTTPException(
                status_code=400,
                detail="CSV contains no ticket records.",
            )

        if len(rows) > MAX_CSV_ROWS:
            raise HTTPException(
                status_code=400,
                detail=f"Maximum {MAX_CSV_ROWS} tickets allowed per upload.",
            )

    except HTTPException:
        raise

    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="CSV must use UTF-8 encoding.",
        )

    except csv.Error:
        raise HTTPException(
            status_code=400,
            detail="Invalid CSV format.",
        )

    finally:
        file.file.close()

    batch_id = f"BATCH-{uuid4().hex.upper()}"

    results = []
    successful = 0
    failed = 0
    skipped = 0
    seen = set()

    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO upload_batches (
                        batch_id,
                        original_filename,
                        total_rows,
                        batch_status,
                        uploaded_by
                    )
                    VALUES (%s, %s, %s, 'processing', %s)
                    """,
                    (batch_id, file.filename, len(rows), user["id"]),
                )

    except Exception:
        logger.exception("Could not create upload batch")
        raise HTTPException(
            status_code=500,
            detail="Could not initialize CSV upload.",
        )

    for row_number, raw_row in enumerate(rows, start=2):

        row = {
            (key or "").strip().lower(): (
                value.strip() if isinstance(value, str) else ""
            )
            for key, value in raw_row.items()
            if key is not None
        }

        try:
            request = TicketSubmissionRequest(
                title=row.get("title", ""),
                description=row.get("description", ""),
                customer_name=row.get("customer_name", ""),
                customer_email=row.get("customer_email", ""),
            )

            fingerprint = (
                request.title.strip().casefold(),
                request.description.strip().casefold(),
                request.customer_email.strip().casefold(),
            )

            if fingerprint in seen:
                skipped += 1
                results.append({
                    "row": row_number,
                    "status": "skipped",
                    "reason": "Duplicate ticket in this CSV.",
                })
                continue

            seen.add(fingerprint)

            with get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT 1
                        FROM submitted_tickets
                        WHERE LOWER(TRIM(ticket_title)) = LOWER(TRIM(%s))
                          AND LOWER(TRIM(ticket_description)) = LOWER(TRIM(%s))
                          AND LOWER(TRIM(customer_email)) = LOWER(TRIM(%s))
                        LIMIT 1
                        """,
                        (
                            request.title,
                            request.description,
                            request.customer_email,
                        ),
                    )

                    existing = cursor.fetchone()

            if existing:
                skipped += 1
                results.append({
                    "row": row_number,
                    "status": "skipped",
                    "reason": "An identical ticket already exists.",
                })
                continue

            response = process_ticket(
                request,
                submission_source="csv",
                upload_batch_id=batch_id,
                source_row_number=row_number,
                assigned_to=user["id"],
                run_analysis=True,
            )

            ticket_id = response["ticket"]["ticket_id"]

            successful += 1

            results.append({
                "row": row_number,
                "status": "success",
                "ticket_id": ticket_id,
                "warnings": response.get("warnings", []),
            })

        except ValidationError as exc:
            failed += 1

            results.append({
                "row": row_number,
                "status": "failed",
                "reason": exc.errors(),
            })

        except HTTPException as exc:
            failed += 1

            results.append({
                "row": row_number,
                "status": "failed",
                "reason": exc.detail,
            })

        except Exception:
            logger.exception("CSV row %s failed", row_number)

            failed += 1

            results.append({
                "row": row_number,
                "status": "failed",
                "reason": "Unexpected error while processing this row.",
            })

    if failed == 0:
        batch_status = "completed"
    elif successful > 0 or skipped > 0:
        batch_status = "partial"
    else:
        batch_status = "failed"

    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE upload_batches
                    SET successful_rows = %s,
                        failed_rows = %s,
                        skipped_rows = %s,
                        batch_status = %s,
                        completed_at = NOW()
                    WHERE batch_id = %s
                    """,
                    (
                        successful,
                        failed,
                        skipped,
                        batch_status,
                        batch_id,
                    ),
                )

    except Exception:
        logger.exception("Could not update upload batch summary")
        raise HTTPException(
            status_code=500,
            detail="Tickets were processed, but batch summary could not be updated.",
        )

    return {
        "success": True,
        "batch_id": batch_id,
        "filename": file.filename,
        "total_rows": len(rows),
        "successful_rows": successful,
        "failed_rows": failed,
        "skipped_rows": skipped,
        "batch_status": batch_status,
        "results": results,
    }


@router.get("/tickets/batches")
def list_upload_batches(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(require_roles('supervisor', 'support_team')),
):
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT batch.*
                    FROM upload_batches AS batch
                    WHERE %s = 'supervisor'
                       OR batch.uploaded_by = %s
                       OR (
                            batch.uploaded_by IS NULL
                            AND EXISTS (
                                SELECT 1 FROM submitted_tickets AS ticket
                                WHERE ticket.upload_batch_id = batch.batch_id
                                  AND ticket.assigned_to = %s
                            )
                       )
                    ORDER BY batch.uploaded_at DESC
                    LIMIT %s OFFSET %s
                    """,
                    (user["role"], user["id"], user["id"], limit, offset),
                )

                batches = cursor.fetchall()

                cursor.execute(
                    """
                    SELECT COUNT(*) AS total
                    FROM upload_batches AS batch
                    WHERE %s = 'supervisor'
                       OR batch.uploaded_by = %s
                       OR (
                            batch.uploaded_by IS NULL
                            AND EXISTS (
                                SELECT 1 FROM submitted_tickets AS ticket
                                WHERE ticket.upload_batch_id = batch.batch_id
                                  AND ticket.assigned_to = %s
                            )
                       )
                    """,
                    (user["role"], user["id"], user["id"]),
                )

                total = cursor.fetchone()["total"]

        return {
            "success": True,
            "total": total,
            "batches": batches,
        }

    except Exception:
        logger.exception("Upload batch listing failed")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve upload history.",
        )


@router.get("/tickets/batches/{batch_id}")
def get_upload_batch(batch_id: str, user: dict = Depends(require_roles('supervisor', 'support_team'))):

    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:

                cursor.execute(
                    """
                    SELECT batch.*
                    FROM upload_batches AS batch
                    WHERE batch.batch_id = %s
                      AND (
                        %s = 'supervisor'
                        OR batch.uploaded_by = %s
                        OR (
                            batch.uploaded_by IS NULL
                            AND EXISTS (
                                SELECT 1 FROM submitted_tickets AS ticket
                                WHERE ticket.upload_batch_id = batch.batch_id
                                  AND ticket.assigned_to = %s
                            )
                        )
                      )
                    """,
                    (batch_id, user["role"], user["id"], user["id"]),
                )

                batch = cursor.fetchone()

                if not batch:
                    raise HTTPException(
                        status_code=404,
                        detail="Upload batch not found.",
                    )

                cursor.execute(
                    """
                    SELECT
                        ticket_id,
                        ticket_title,
                        ticket_status,
                        analysis_status,
                        bart_primary_category,
                        gemini_primary_category,
                        confirmed_primary_category,
                        classification_status,
                        confirmation_id,
                        priority,
                        priority_status,
                        priority_signals,
                        confirmed_priority_signals,
                        sentiment,
                        sentiment_breakdown,
                        submission_source,
                        source_row_number,
                        created_at
                    FROM submitted_tickets
                    WHERE upload_batch_id = %s
                      AND (%s = 'supervisor' OR assigned_to = %s)
                    ORDER BY source_row_number
                    """,
                    (batch_id, user["role"], user["id"]),
                )

                tickets = cursor.fetchall()

        return {
            "success": True,
            "batch": batch,
            "tickets": tickets,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Upload batch retrieval failed")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve upload batch.",
        )


@router.get("/tickets/batches/{batch_id}/export")
def export_upload_batch(batch_id: str, user: dict = Depends(require_roles('supervisor', 'support_team'))):

    fieldnames = [
        "ticket_id",
        "ticket_title",
        "ticket_description",
        "customer_name",
        "customer_email",
        "ticket_status",
        "submission_source",
        "upload_batch_id",
        "source_row_number",
        "created_at",
        "updated_at",
        "bart_primary_category",
        "bart_category_score",
        "gemini_primary_category",
        "gemini_secondary_categories",
        "confirmed_primary_category",
        "confirmed_secondary_categories",
        "classification_status",
        "confirmation_id",
        "security_signal",
        "scope_signal",
        "severity_signal",
        "business_impact_signal",
        "workaround_signal",
        "priority",
        "priority_status",
        "confirmed_priority_signals",
        "sentiment",
        "sentiment_breakdown",
        "sentiment_score",
        "ticket_summary",
        "team_recommendation",
        "similar_tickets",
        "accepted_resolutions",
        "analysis_status",
    ]

    query = """
        SELECT
            ticket_id,
            ticket_title,
            ticket_description,
            customer_name,
            customer_email,
            ticket_status,
            submission_source,
            upload_batch_id,
            source_row_number,
            created_at,
            updated_at,
            bart_primary_category,
            bart_category_score,
            gemini_primary_category,
            gemini_secondary_categories,
            confirmed_primary_category,
            confirmed_secondary_categories,
            classification_status,
            confirmation_id,
            priority_signals,
            priority,
            priority_status,
            confirmed_priority_signals,
            sentiment,
            sentiment_breakdown,
            sentiment_score,
            ticket_summary,
            team_recommendation,
            similar_tickets,
            accepted_resolutions,
            analysis_status
        FROM submitted_tickets
        WHERE upload_batch_id = %s
          AND (%s = 'supervisor' OR assigned_to = %s)
        ORDER BY source_row_number
    """

    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:

                cursor.execute(
                    """
                    SELECT 1
                    FROM upload_batches
                    WHERE batch_id = %s
                      AND (
                        %s = 'supervisor'
                        OR upload_batches.uploaded_by = %s
                        OR (
                            upload_batches.uploaded_by IS NULL
                            AND EXISTS (
                                SELECT 1 FROM submitted_tickets AS ticket
                                WHERE ticket.upload_batch_id = upload_batches.batch_id
                                  AND ticket.assigned_to = %s
                            )
                        )
                      )
                    """,
                    (batch_id, user["role"], user["id"], user["id"]),
                )

                batch = cursor.fetchone()

                if not batch:
                    raise HTTPException(
                        status_code=404,
                        detail="Upload batch not found.",
                    )

                cursor.execute(query, (batch_id, user["role"], user["id"]))
                tickets = cursor.fetchall()

        output = io.StringIO(newline="")

        writer = csv.DictWriter(
            output,
            fieldnames=fieldnames,
            extrasaction="ignore",
        )

        writer.writeheader()

        for ticket in tickets:
            row = {}

            priority_signals = ticket.get("priority_signals") or {}

            row["security_signal"] = priority_signals.get("security")
            row["scope_signal"] = priority_signals.get("scope")
            row["severity_signal"] = priority_signals.get("severity")
            row["business_impact_signal"] = priority_signals.get(
                "business_impact"
            )
            row["workaround_signal"] = priority_signals.get("workaround")

            for field in fieldnames:
                if field in {
                    "security_signal",
                    "scope_signal",
                    "severity_signal",
                    "business_impact_signal",
                    "workaround_signal",
                }:
                    continue

                value = ticket.get(field)

                if isinstance(value, (dict, list)):
                    value = json.dumps(
                        value,
                        ensure_ascii=False,
                    )

                elif hasattr(value, "isoformat"):
                    value = value.isoformat()

                row[field] = value

            writer.writerow(row)

        output.seek(0)

        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="analysed_{batch_id}.csv"'
                )
            },
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception("CSV export failed")
        raise HTTPException(
            status_code=500,
            detail="Could not export analysed tickets.",
        )
