# SupportIQ API Documentation

## 1. Overview

SupportIQ exposes a FastAPI REST API for ticket submission and management, AI-assisted analysis, human confirmation, knowledge-base feedback, and CSV batch processing.

### Base URLs

| Purpose | URL |
|---|---|
| API base | `http://127.0.0.1:8000` |
| Swagger UI | `http://127.0.0.1:8000/docs` |
| Health check | `http://127.0.0.1:8000/health` |

All application endpoints listed in Sections 3–8 are mounted under the `/api` prefix. Request and response bodies use JSON unless an endpoint explicitly accepts or returns a file.

### General behaviour

- Pydantic validates request bodies. Invalid request bodies normally return HTTP 422.
- Endpoints may return HTTP 400 for invalid values or rejected input.
- Database-backed endpoints may return HTTP 404 when the requested ticket or batch does not exist.
- Internal processing failures generally return HTTP 500. The priority analysis endpoint also returns HTTP 503 for selected temporary service failures.
- AI outputs are decision-support results. Classification and priority confirmation endpoints preserve explicit human review workflows.

\nFor authentication, role permissions, ticket ownership/assignment, resolution lifecycle, knowledge-candidate review and feature-specific test coverage, see the [Authentication, RBAC and Resolution Workflow guide](AUTHENTICATION_RBAC_RESOLUTION_WORKFLOW.md).\n\n## 2. API endpoint index

The endpoint index below lists the core ticket, analysis, human-review, and bulk-processing routes. Resolution-lifecycle routes are listed in Section 3.9 and the linked workflow guide.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Register a Client account |
| POST | `/api/auth/login` | Sign in with email and password |
| POST | `/api/auth/token` | Obtain an OAuth2 bearer token for Swagger UI |
| GET | `/api/auth/me` | Retrieve the authenticated user |
| POST | `/api/auth/support-users` | Create a Support Team account (Supervisor) |
| GET | `/api/auth/support-users` | List Support Team accounts (Supervisor) |
| PATCH | `/api/auth/support-users/{user_id}/status` | Activate/deactivate a Support Team account (Supervisor) |
| PATCH | `/api/tickets/{ticket_id}/assign` | Assign or unassign a ticket (Supervisor) |
| POST | `/api/tickets/{ticket_id}/analyze` | Re-run analysis on an existing ticket (assigned Support Team) |
| GET | `/api/classification-categories` | List configured classification categories |
| POST | `/api/classification-categories` | Create a classification category (Supervisor) |
| POST | `/api/tickets` | Submit and analyse a ticket |
| GET | `/api/tickets` | List tickets with pagination and optional filters |
| GET | `/api/tickets/{ticket_id}` | Retrieve ticket details |
| PATCH | `/api/tickets/{ticket_id}/status` | Update ticket status |
| POST | `/api/tickets/{ticket_id}/confirm-classification` | Save human-confirmed ticket categories |
| POST | `/api/tickets/{ticket_id}/confirm-priority` | Save human-confirmed priority signals and recalculated priority |
| POST | `/api/tickets/{ticket_id}/accepted-resolutions` | Legacy accepted-resolution storage; similar-ticket decisions use the audited resolution-feedback route |
| POST | `/api/classify-category` | Run standalone BART category classification |
| POST | `/api/analyze-sentiment` | Run standalone sentiment analysis |
| POST | `/api/analyze-priority` | Extract priority signals and calculate priority |
| POST | `/api/confirm-priority` | Recalculate priority from supplied signals without updating a ticket |
| POST | `/api/knowledge-base/recommend` | Run classification, knowledge-base retrieval, and provisional team recommendation |
| POST | `/api/knowledge-base/feedback` | Save accepted/rejected knowledge-base recommendation feedback |
| POST | `/api/classification/confirm` | Save a standalone classification confirmation |
| POST | `/api/summarize-ticket` | Generate a ticket summary |
| POST | `/api/tickets/bulk-upload` | Upload and process a CSV batch |
| GET | `/api/tickets/batches` | List upload batches |
| GET | `/api/tickets/batches/{batch_id}` | Retrieve batch metadata and its ticket rows |
| GET | `/api/tickets/batches/{batch_id}/export` | Export analysed batch data as CSV |

The application also exposes `GET /` and `GET /health` outside the `/api` prefix.

## 3. Ticket management

### 3.1 Submit a ticket

```http
POST /api/tickets
```

Creates a ticket, runs the available analysis stages, and persists the ticket and analysis results.

Request body:

```json
{
  "title": "Unable to access company email",
  "description": "I cannot sign in to my company email account.",
  "customer_name": "Example Customer",
  "customer_email": "customer@example.com"
}
```

| Field | Type | Required | Validation |
|---|---|---|---|
| title | string | Yes | 3–250 characters |
| description | string | Yes | 5–5000 characters |
| customer_name | string | Yes | 2–150 characters |
| customer_email | string | Yes | 5–255 characters |

Success response: HTTP 201.

The response contains:
- `success` and a submission message.
- `ticket`: the saved ticket ID, supplied ticket fields, status, and timestamps.
- `analysis.status`: `analyzed` or `partial`.
- `analysis.classification`: BART/Gemini classification comparison and review state when available.
- `analysis.priority`: calculated priority, rule result, and extracted signals when available.
- `analysis.sentiment`: sentiment result when available.
- `analysis.summary`: generated summary result when available.
- `analysis.team_recommendation` and `analysis.similar_tickets` when available.
- `warnings`: stage-level warnings for analysis steps that could not be completed.

An individual analysis-stage failure can result in a saved ticket with `analysis.status = "partial"`. A failure to persist the ticket returns HTTP 500 and the submission is not reported as successful.

### 3.2 List tickets

```http
GET /api/tickets
```

Query parameters:

| Parameter | Type | Default | Constraints / purpose |
|---|---|---:|---|
| limit | integer | 20 | 1–100 records per page |
| offset | integer | 0 | Must be 0 or greater |
| source | string | — | Optional: `manual` or `csv` |
| batch_id | string | — | Optional upload batch identifier |

The response contains `success`, `total` (matching record count), and `tickets` (the current page).

### 3.3 Get ticket details

```http
GET /api/tickets/{ticket_id}
```

Returns `success` and the matching `ticket` record. Returns HTTP 404 if the ticket ID is not found.

### 3.4 Update ticket status

```http
PATCH /api/tickets/{ticket_id}/status
```

Request body:

```json
{
  "status": "In Progress"
}
```

Allowed values are `Open`, `In Progress`, `Resolved`, and `Closed`.

The response contains `success`, `ticket_id`, the updated `ticket_status`, and `updated_at`. Returns HTTP 404 if the ticket does not exist.

### 3.5 Legacy accepted-resolution endpoint

```http
POST /api/tickets/{ticket_id}/accepted-resolutions
```

Request body:

```json
{
  "resolution": {
    "description": "The account access issue was resolved after the account was re-enabled."
  }
}
```

The `resolution` field must be a non-empty object. The endpoint appends the resolution to the ticket's accepted-resolution list unless the same object is already present.

The response contains `success`, a message, `ticket_id`, and the saved `accepted_resolutions`. Returns HTTP 404 if the ticket does not exist.

### 3.5 Assign a ticket to a Support Team member

```http
PATCH /api/tickets/{ticket_id}/assign
```

Access: Supervisor only.

Request body:

```json
{
  "assigned_to": 12
}
```

`assigned_to` is the ID of an active Support Team account. Set it to `null` to unassign the ticket.

Returns `success` and a `ticket` object containing `ticket_id`, `assigned_to` and `updated_at`. An invalid or inactive Support Team account returns HTTP 400; a missing ticket returns HTTP 404.


## 4. AI-assisted analysis

### 4.1 Standalone category classification

```http
POST /api/classify-category
```

Request body:

```json
{
  "description": "I cannot sign in to my company email account."
}
```

The description must contain 5–5000 characters.

This endpoint calls the standalone category classifier and returns `success` together with the classifier result, including its predicted category, scores, and scope information when provided by the classifier. This endpoint is separate from the full ticket-submission pipeline, which compares BART and Gemini classification results.

### 4.2 Standalone sentiment analysis

```http
POST /api/analyze-sentiment
```

Request body:

```json
{
  "description": "I cannot sign in to my company email account."
}
```

The description must contain 5–5000 characters.

The response contains `success`, `sentiment`, `score`, and `model`. The active sentiment module uses `Horizon-Labs/multilingual-sentiment-small`. Sentiment is analysed independently and is not used by the deterministic priority rules.

### 4.3 Priority analysis

```http
POST /api/analyze-priority
```

Request body:

```json
{
  "description": "The finance application is unavailable to multiple users.",
  "category": "Technical Issue"
}
```

| Field | Type | Required | Validation |
|---|---|---|---|
| description | string | Yes | 5–5000 characters |
| category | string or null | No | Optional category context |

Gemini extracts five impact signals. The Python priority engine validates those signals and applies deterministic rules. The response contains `success`, `signals`, and the priority result, including `priority`, `status`, `reason`, and `rule_fired` when a rule result is returned.

Allowed signal fields and values:

| Signal | Allowed values |
|---|---|
| security | `Yes`, `Suspected`, `No`, `Unknown` |
| scope | `Organization-wide`, `Multiple users`, `Individual`, `Unknown` |
| severity | `Total outage`, `Degraded`, `Minor`, `Unknown` |
| business_impact | `Critical`, `Important`, `Non-critical`, `None`, `Unknown` |
| workaround | `Available`, `Unavailable`, `Unknown` |

The rule engine can return `Critical`, `High`, `Medium`, `Low`, or `Review`. For `Review`, the priority is not assigned. Sentiment is not an input to this calculation.

### 4.4 Recalculate priority from supplied signals

```http
POST /api/confirm-priority
```

This standalone endpoint recalculates priority from supplied signals; it does not persist a ticket confirmation.

Request body:

```json
{
  "category": "Technical Issue",
  "signals": {
    "security": "No",
    "scope": "Multiple users",
    "severity": "Degraded",
    "business_impact": "Important",
    "workaround": "Unavailable"
  }
}
```

All five signal fields are required and must use the allowed values in Section 4.3. `category` is optional. The response contains `success`, `confirmed_signals`, and the recalculated priority result.

### 4.5 Knowledge-base recommendation

```http
POST /api/knowledge-base/recommend
```

Request body:

```json
{
  "description": "Users cannot connect to the corporate Wi-Fi network.",
  "top_k": 5
}
```

| Field | Type | Required | Default / constraints |
|---|---|---|---|
| description | string | Yes | 5–5000 characters |
| top_k | integer | No | Default 5; range 1–10 |

The endpoint runs the knowledge-base analysis pipeline. Its result can include:
- `status` and a human-readable `message`.
- `classification`, including BART/Gemini comparison and review status.
- `team_recommendation` and `team_recommendation_status`, when available.
- `results`, containing retrieved knowledge-base candidates and similarity scores.
- `top_similarity_score` and `similarity_threshold` when candidates are returned.

The current similarity threshold is 0.70. A result at or above the threshold is a candidate match, not an automatically accepted resolution; human verification is still required. Lower-scoring candidates are returned for manual review. The pipeline can also return `no_candidates`, `manual_review`, or `out_of_scope` depending on its results and classification checks.

### 4.6 Save knowledge-base recommendation feedback

```http
POST /api/knowledge-base/feedback
```

Request body:

```json
{
  "issue_id": "KB-001",
  "ticket_description": "Users cannot connect to the corporate Wi-Fi network.",
  "decision": "accepted",
  "similarity_score": 0.82
}
```

| Field | Type | Required | Validation |
|---|---|---|---|
| issue_id | string | Yes | 1–20 characters |
| ticket_description | string | Yes | 5–5000 characters |
| decision | string | Yes | `accepted` or `rejected` |
| similarity_score | number | Yes | 0–1 |

The response contains `success`, a message, `feedback_id`, and `created_at`.

### 4.7 Generate a ticket summary

```http
POST /api/summarize-ticket
```

Request body:

```json
{
  "description": "The application is unavailable for several finance users.",
  "primary_category": "Application Performance",
  "secondary_categories": [],
  "identified_issues": []
}
```

| Field | Type | Required | Validation |
|---|---|---|---|
| description | string | Yes | 5–5000 characters |
| primary_category | string or null | No | Optional |
| secondary_categories | array of strings | No | Defaults to an empty array |
| identified_issues | array of objects | No | Defaults to an empty array |

The response is the summary result returned by the summarization module. The endpoint does not itself save a ticket.

## 5. Human confirmation

### 5.1 Confirm categories on an existing ticket

```http
POST /api/tickets/{ticket_id}/confirm-classification
```

Request body:

```json
{
  "confirmed_primary_category": "Account / Authentication",
  "confirmed_secondary_categories": []
}
```

The primary category must be one of the application's configured categories. Secondary categories must also be valid, unique, and different from the primary category.

The endpoint saves the human confirmation, updates the ticket's classification status to `confirmed`, and attempts to generate a team recommendation using the confirmed categories. A team-recommendation failure does not undo a successfully saved category confirmation; the response reports the recommendation status separately.

### 5.2 Confirm priority on an existing ticket

```http
POST /api/tickets/{ticket_id}/confirm-priority
```

Request body:

```json
{
  "signals": {
    "security": "No",
    "scope": "Individual",
    "severity": "Degraded",
    "business_impact": "Non-critical",
    "workaround": "Available"
  }
}
```

The `signals` object must contain exactly the five fields and allowed values listed in Section 4.3. The endpoint selects the best available ticket category, recalculates priority, and persists the human-confirmed signals, priority, and priority status.

### 5.3 Standalone classification confirmation

```http
POST /api/classification/confirm
```

This endpoint records a classification confirmation independently of an existing submitted-ticket ID.

Request body:

```json
{
  "ticket_description": "I cannot sign in to my company email account.",
  "bart_primary_category": "Account / Authentication",
  "gemini_primary_category": "Account / Authentication",
  "gemini_secondary_categories": [],
  "identified_issues": [],
  "confirmed_primary_category": "Account / Authentication",
  "confirmed_secondary_categories": []
}
```

The endpoint validates all supplied categories against the configured category list, rejects duplicate secondary categories, and prevents the primary category from also appearing as a secondary category. It saves the confirmation and attempts a team recommendation using the confirmed categories.

## 6. CSV bulk processing

### 6.1 Upload tickets

```http
POST /api/tickets/bulk-upload
```

Content type: `multipart/form-data`

Form field:

| Field | Type | Required |
|---|---|---|
| file | CSV file | Yes |

Required CSV headers:

```text
title,description,customer_name,customer_email
```

Current limits and behaviour:
- Maximum file size: 5 MB.
- Maximum rows: 100 ticket records.
- File encoding: UTF-8 (UTF-8 with BOM is also accepted).
- Empty files, missing required headers, invalid CSV, and non-CSV filenames are rejected.
- Duplicate rows within the upload and tickets already present in the database are skipped.
- Each accepted row is processed through the same ticket service used for manual ticket submission.
- Row-level validation or processing failures are recorded in the batch result.

The response includes `success`, `batch_id`, `filename`, `total_rows`, `successful_rows`, `failed_rows`, `skipped_rows`, `batch_status`, and per-row `results`. Batch status can be `completed`, `partial`, or `failed`.

### 6.2 List upload batches

```http
GET /api/tickets/batches
```

Query parameters:

| Parameter | Type | Default | Constraints |
|---|---|---:|---|
| limit | integer | 20 | 1–100 |
| offset | integer | 0 | Must be 0 or greater |

Returns `success`, `total`, and the paginated `batches` list.

### 6.3 Get batch details

```http
GET /api/tickets/batches/{batch_id}
```

Returns `success`, the batch metadata in `batch`, and its associated ticket rows in `tickets`. Returns HTTP 404 if the batch ID does not exist.

### 6.4 Export an analysed batch

```http
GET /api/tickets/batches/{batch_id}/export
```

Returns a CSV download containing ticket identity and customer fields, ticket status, submission and batch metadata, BART/Gemini/confirmed categories, classification status, individual priority signals, priority and confirmation fields, sentiment, summary, team recommendation, similar-ticket results, accepted resolutions, and analysis status.

Returns HTTP 404 if the batch does not exist or no ticket records are available for export.

## 7. Root and health endpoints

| Method | Path | Success response |
|---|---|---|
| GET | `/` | `{"message": "Support Ticket Intelligence API is running!"}` |
| GET | `/health` | `{"status": "healthy"}` |

These endpoints are defined on the FastAPI application and are not mounted under `/api`.

## 8. Error handling reference

| HTTP status | Meaning in this API |
|---|---|
| 201 | Ticket created successfully |
| 400 | Invalid input or a business-rule validation error, including an invalid assignment or unsupported ticket status |
| 401 | Missing, invalid or expired bearer token; or invalid login credentials |\n| 403 | Authenticated user does not have the required role or permission |\n| 404 | Ticket, batch, Support Team account or other requested resource not found; or no exportable batch tickets |\n| 409 | Duplicate account/category, conflicting resolution state, or another resource-state conflict |
| 413 | Uploaded CSV exceeds the 5 MB size limit |
| 422 | Pydantic or FastAPI request validation failed |
| 500 | Unexpected processing, persistence, or internal service failure |
| 503 | Priority analysis service, Gemini dependency, or classification-category storage temporarily unavailable |

The exact error body depends on the endpoint and FastAPI exception handler. Do not assume every endpoint returns an identical error schema.

## 9. Frontend integration and end-to-end workflow

The primary ticket-submission workflow is:

1. The frontend submits the ticket fields to `POST /api/tickets`.
2. The ticket service runs the knowledge-base pipeline, which compares BART and Gemini classification, retrieves knowledge-base candidates, and may generate a provisional team recommendation.
3. The service extracts priority signals with Gemini and applies deterministic Python priority rules.
4. The service runs sentiment analysis and ticket summarisation.
5. The service collects stage-level warnings, persists the ticket and available results, and returns the assembled response.
6. The frontend displays the analysis and supports human category/priority confirmation through the ticket-specific confirmation endpoints.

The standalone analysis endpoints remain available for independent analysis requests and testing. They are not a description of the primary ticket-submission sequence.

## 10. Running and exploring the API

From the repository root, activate the project's Python virtual environment and run:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Open Swagger UI at:

```text
http://127.0.0.1:8000/docs
```

Swagger UI is generated from the active FastAPI route definitions and should be used to inspect the live request schemas and response models. This Markdown document summarises the route implementation; when the implementation changes, update this reference and verify it against Swagger UI and the route modules.


### 3.6 Re-run analysis on an existing ticket

```http
POST /api/tickets/{ticket_id}/analyze
```

Access: authenticated Support Team member. The backend service checks that the ticket is assigned to the requesting Support Team member before processing it.

This endpoint reruns the existing-ticket analysis workflow and returns the result produced by the ticket analysis service. It does not create a new ticket. A ticket that is not accessible to the requesting Support Team member is reported as not found.

### 3.7 Classification category management

#### List configured categories

```http
GET /api/classification-categories
```

Access: Supervisor or Support Team.

Returns `success` and `categories`, an array of objects containing `name` and `description`. Returns HTTP 503 if the configured category list cannot be loaded.

#### Create a category

```http
POST /api/classification-categories
```

Access: Supervisor only.

Request body:

```json
{
  "name": "New Category",
  "description": "A clear description of the type of support issue covered."
}
```

| Field | Type | Required | Validation |
|---|---|---|---|
| name | string | Yes | 2–100 characters |
| description | string | Yes | 10–1000 characters |

Returns HTTP 201 with `success`, a message, and the created `category` record. Blank values are rejected with HTTP 400, duplicate names with HTTP 409, and category-storage failures with HTTP 503.

### 3.8 Authentication and Support Team account management

Protected endpoints use a bearer access token in the `Authorization: Bearer <token>` header. Tokens are signed with HS256 and use the configured `ACCESS_TOKEN_EXPIRE_MINUTES` lifetime (60 minutes by default). A valid token is required for protected routes; role restrictions are enforced by the backend.

#### Register a Client account

```http
POST /api/auth/register
```

Access: Public. Registration always creates a `client` account.

Request body:

```json
{
  "name": "Example Customer",
  "email": "customer@example.com",
  "password": "example-password"
}
```

`name` must contain 2–150 characters, `email` 5–255 characters and match a basic email format, and `password` 8–128 characters. Email is trimmed and normalised to lowercase.

Returns HTTP 201 with `success`, `access_token`, `token_type` (`bearer`) and the created `user`. Duplicate email addresses return HTTP 409.

#### Sign in

```http
POST /api/auth/login
```

Access: Public.

Request body:

```json
{
  "email": "customer@example.com",
  "password": "example-password"
}
```

Returns `success`, `access_token`, `token_type` and public `user` details. Invalid credentials and inactive accounts return HTTP 401.

#### Obtain an OAuth2 token for Swagger UI

```http
POST /api/auth/token
```

Access: Public. Accepts `application/x-www-form-urlencoded` fields `username` and `password`; supply the account email as `username`. This endpoint supports the OAuth2 password form used by Swagger UI.

Returns `access_token` and `token_type` (`bearer`). Invalid credentials and inactive accounts return HTTP 401.

#### Get the current user

```http
GET /api/auth/me
```

Access: Authenticated.

Returns `success` and the authenticated `user` details. Missing, invalid or expired tokens return HTTP 401.

#### Create a Support Team account

```http
POST /api/auth/support-users
```

Access: Supervisor only. Uses the same `name`, `email` and `password` fields and validation as Client registration, but creates a `support_team` account. Returns HTTP 201 with `success`, `user` and `created_by`.

#### List Support Team accounts

```http
GET /api/auth/support-users
```

Access: Supervisor only. Returns `success` and a `users` array containing account ID, name, email, active status and creation timestamp.

#### Activate or deactivate a Support Team account

```http
PATCH /api/auth/support-users/{user_id}/status
```

Access: Supervisor only.

Request body:

```json
{
  "is_active": false
}
```

| Field | Type | Required | Validation |
|---|---|---|---|
| is_active | boolean | Yes | Whether the account is active |
| new_password | string or null | No | 8–128 characters when supplied; required when reactivating |

Returns `success`, the updated `user` and a status message. Returns HTTP 404 if the Support Team account does not exist. Reactivation without a new password returns HTTP 422.

### 3.9 Resolution lifecycle and similar-ticket feedback

The current resolution workflow keeps historical recommendations separate from resolutions created for the ticket being handled.

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/api/tickets/{ticket_id}/resolutions` | Supervisor; assigned Support Team; owning Client (current approved resolution only) | Read resolution-attempt history |
| POST | `/api/tickets/{ticket_id}/resolutions` | Assigned Support Team | Create an actual resolution attempt with root cause and steps |
| POST | `/api/tickets/{ticket_id}/resolutions/{resolution_id}/unsuccessful` | Assigned Support Team | Mark an attempt unsuccessful with notes |
| POST | `/api/tickets/{ticket_id}/resolutions/{resolution_id}/verify` | Assigned Support Team | Submit verification notes and send the attempt for Supervisor review |
| GET | `/api/tickets/{ticket_id}/resolution-feedback` | Supervisor; assigned Support Team | Read saved Accept/Decline decisions |
| POST | `/api/tickets/{ticket_id}/resolution-feedback` | Supervisor; assigned Support Team | Save an Accept/Decline decision for a historical recommendation |
| GET | `/api/knowledge-candidates` | Supervisor | List pending actual-resolution candidates |
| POST | `/api/knowledge-candidates/{candidate_id}/decision` | Supervisor | Approve or reject a candidate; rejection requires a reason |
| POST | `/api/tickets/{ticket_id}/client-resolution-feedback` | Owning Client | Confirm or dispute a Supervisor-approved resolution |

Historical recommendation feedback request:

```json
{
  "source_issue_id": "RES-21",
  "source_ticket_id": "TKT-SOURCE",
  "source_resolution_id": 21,
  "decision": "accepted",
  "decision_reason": "The proposed steps match the symptoms."
}
```

For a curated Knowledge Base recommendation, send its `source_issue_id` and `decision`; omit both source-ticket identifiers. For an approved ticket-resolution recommendation, provide the source ticket and resolution identifiers returned with the recommendation. The decision is stored in `ticket_resolution_feedback` and upserted by current ticket plus source issue, preventing duplicate rows. Accepting guidance does not resolve the current ticket or create another knowledge record. Declining it does not alter the current ticket.

An actual resolution attempt is stored in `ticket_resolutions`. Support Team submission creates a pending Supervisor-review candidate in `resolved_ticket_knowledge`; no embedding is generated at this stage. Supervisor approval generates/uses the embedding, records the approved resolution in `approved_ticket_resolutions`, and marks the current resolution and ticket as verified/Resolved. Rejection requires a reason, does not create searchable knowledge, and leaves the ticket unresolved so another attempt can be submitted.

The curated `knowledge_base` table is not modified by this workflow. Retrieval independently searches `knowledge_base` and `approved_ticket_resolutions`, then combines and ranks their results. `ticket_resolution_feedback` is an audit/feedback table, not a retrieval corpus. The legacy `resolved_ticket_knowledge` table remains the Supervisor review queue and is not queried as an approved retrieval corpus.
