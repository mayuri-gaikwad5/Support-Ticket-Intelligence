# SupportIQ API Documentation

## 1. Overview

The SupportIQ backend is a FastAPI application. Routes are registered in `backend/app/api/router.py` and mounted under the `/api` prefix.

- Local base URL: `http://127.0.0.1:8000`
- Interactive OpenAPI / Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `GET /health`

Unless an endpoint uploads a file or returns a CSV export, requests and responses use JSON. Pydantic request schemas validate structured inputs. The live OpenAPI document at `/openapi.json` is the authoritative runtime contract.

## 2. Ticket management

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/tickets` | Validate, analyse, and persist one ticket |
| GET | `/api/tickets` | List tickets with pagination and optional filters |
| GET | `/api/tickets/{ticket_id}` | Retrieve one ticket |
| PATCH | `/api/tickets/{ticket_id}/status` | Update ticket status |
| POST | `/api/tickets/{ticket_id}/confirm-classification` | Save human-confirmed categories and refresh team recommendation |
| POST | `/api/tickets/{ticket_id}/confirm-priority` | Save confirmed impact signals and recalculate priority |
| POST | `/api/tickets/{ticket_id}/accepted-resolutions` | Save a human-accepted resolution |

### 2.1 Submit a ticket

`POST /api/tickets` returns HTTP 201 when the ticket is successfully persisted.

Request schema: `TicketSubmissionRequest` in `backend/app/schemas/ticket.py`.

| Field | Type | Required | Validation |
|---|---|---|---|
| title | string | Yes | 3–250 characters |
| description | string | Yes | 5–5000 characters |
| customer_name | string | Yes | 2–150 characters |
| customer_email | string | Yes | 5–255 characters |

The ticket service creates a generated ticket identifier and orchestrates classification/knowledge-base analysis, priority, sentiment, and summarization. Analysis-stage failures are returned as warnings and can result in `analysis.status = "partial"`. A database insertion failure returns an error; the API does not claim the ticket was saved.

The response includes the saved ticket metadata, available analysis outputs, and warnings. Use the running Swagger UI for the exact response schema.

### 2.2 List tickets

`GET /api/tickets`

| Query parameter | Default | Constraints | Purpose |
|---|---:|---|---|
| limit | 20 | 1–100 | Maximum rows in this page |
| offset | 0 | 0 or greater | Pagination offset |
| source | none | `manual` or `csv` | Filter by submission source |
| batch_id | none | string | Filter by CSV batch |

The response contains `success`, `total`, and `tickets`. `total` is the total count matching the filters, not the number of rows in the current page.

### 2.3 Ticket details and actions

- `GET /api/tickets/{ticket_id}` returns a ticket or HTTP 404 if it does not exist.
- `PATCH /api/tickets/{ticket_id}/status` accepts a JSON `status` value of `Open`, `In Progress`, `Resolved`, or `Closed`.
- `POST /api/tickets/{ticket_id}/confirm-classification` accepts a confirmed primary category and a list of confirmed secondary categories. Categories are validated against the application's category set. The service records a confirmation and generates a new team recommendation using the confirmed categories.
- `POST /api/tickets/{ticket_id}/confirm-priority` accepts a `signals` object. The priority engine validates the signal values and recalculates the priority.
- `POST /api/tickets/{ticket_id}/accepted-resolutions` accepts a non-empty `resolution` object and appends it to the ticket's accepted-resolution JSON array unless the same object is already present.

## 3. Bulk CSV processing

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/tickets/bulk-upload` | Upload and process a CSV |
| GET | `/api/tickets/batches` | List upload batches |
| GET | `/api/tickets/batches/{batch_id}` | Retrieve batch summary and ticket rows |
| GET | `/api/tickets/batches/{batch_id}/export` | Export batch results |

### 3.1 Upload constraints

`POST /api/tickets/bulk-upload` uses multipart form data with a file field named `file`.

- File extension must be `.csv`.
- Maximum file size: 5 MB.
- Maximum records: 100 per upload.
- Encoding: UTF-8 (UTF-8 BOM is accepted).
- Required columns: `title`, `description`, `customer_name`, `customer_email`.

Each row is validated and passed through the same ticket-processing service used by single-ticket submission. Duplicate rows within the file and identical existing tickets are skipped. The response reports successful, failed, and skipped rows and includes row-level results. Batch status is `completed`, `partial`, or `failed`.

### 3.2 Batch listing

`GET /api/tickets/batches` supports `limit` (default 20, 1–100) and `offset` (default 0, non-negative). Batch details include the associated ticket records. The export endpoint returns a downloadable CSV response.

## 4. Analysis and AI endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/classify-category` | Run BART scope/category classification |
| POST | `/api/analyze-sentiment` | Run sentiment analysis |
| POST | `/api/analyze-priority` | Extract impact signals and calculate priority |
| POST | `/api/confirm-priority` | Recalculate priority from supplied confirmed signals |
| POST | `/api/knowledge-base/recommend` | Run classification, knowledge-base retrieval, and provisional team recommendation |
| POST | `/api/summarize-ticket` | Generate a ticket summary |
| POST | `/api/classification/confirm` | Save a standalone classification confirmation and request team recommendation |
| POST | `/api/knowledge-base/feedback` | Save accepted/rejected feedback for a KB recommendation |

The request schemas are declared beside their route handlers in `backend/app/api/routes/`. Most description-based endpoints accept a `description` string constrained to 5–5000 characters. The knowledge-base recommendation endpoint also accepts `top_k` from 1 to 10 (default 5).

### 4.1 Classification

`POST /api/classify-category` invokes the BART zero-shot classifier and returns its scope and category results. This standalone endpoint does not itself run the complete BART/Gemini comparison pipeline used by ticket processing.

### 4.2 Knowledge-base recommendation

`POST /api/knowledge-base/recommend` invokes the knowledge-base analysis pipeline. It compares BART and Gemini classification, retrieves candidate knowledge-base issues using MiniLM embeddings and pgvector, and can generate a provisional team recommendation. A similarity score at or above the configured 0.70 threshold is a candidate match only; human verification is required.

### 4.3 Priority

`POST /api/analyze-priority` extracts structured impact signals with Gemini and passes them to the deterministic priority engine. `POST /api/confirm-priority` recalculates priority from supplied signals. Sentiment is not a priority input.

### 4.4 Sentiment and summary

`POST /api/analyze-sentiment` returns a sentiment label, model score, and model identifier. `POST /api/summarize-ticket` returns the generated summary. Both are also called by the ticket submission service as part of the integrated ticket workflow.

## 5. Human feedback and confirmation persistence

- Classification confirmation records are written to `classification_confirmations`.
- Recommendation feedback records are written to `recommendation_feedback`.
- Ticket confirmation, priority, accepted resolutions, and ticket status are written to `submitted_tickets`.

These are separate workflows. A model prediction is not automatically a human confirmation, and a retrieved resolution is not accepted until the user submits the acceptance action.

## 6. Error handling

Common responses include:

| HTTP status | Meaning |
|---|---|
| 201 | Ticket created successfully |
| 400 | Invalid input or business-rule validation failure |
| 404 | Requested ticket or upload batch not found |
| 413 | CSV exceeds the configured file-size limit |
| 422 | FastAPI/Pydantic request validation failure |
| 500 | Unexpected processing or persistence failure |
| 503 | A temporarily unavailable AI service, where handled by the route |

Exact error payloads depend on the route and FastAPI exception handling. Consult the running Swagger UI for the current OpenAPI contract.

## 7. Frontend integration and pagination note

The React application uses its API client to call the FastAPI routes. Ticket submission is integrated through `POST /api/tickets`; ticket list and detail views use the ticket-management endpoints.

The ticket list endpoint defaults to 20 records per request. A client that calls `GET /api/tickets` without pagination parameters receives only the first page, even though the response's `total` field may be larger. Dashboard or aggregate views must account for pagination before treating a page of tickets as the complete dataset.

## 8. Related documentation

- [Architecture diagrams](architecture/ARCHITECTURE_DIAGRAMS.md)
- [Project technical documentation](PROJECT_TECHNICAL_DOCUMENTATION.md)
- [Repository README](../README.md)
