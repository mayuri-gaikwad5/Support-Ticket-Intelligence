# SupportIQ — Authentication, RBAC and Resolution Workflow

**Implementation merged:** 20 December 2026  
**Pull request:** [#4 — Implement Authentication, Role-Based Access Control and Resolution Workflow](https://github.com/mayuri-gaikwad5/Support-Ticket-Intelligence/pull/4)  
**Merge commit:** `0d56e826ab1571c6776f795258954729d1bbefb6`  
**Status:** Merged into `main`

This document is the implementation and regression-test record for the authentication, role-based access control (RBAC), ticket assignment, resolution history, client feedback, and supervisor knowledge-review features. Update it whenever one of these workflows, its permissions, database schema, API contract, or tests change.

## 1. Feature summary

The feature adds authenticated user accounts and separates responsibilities across three roles. It also introduces a traceable resolution lifecycle: Support Team members record and verify attempts, Clients confirm whether the issue is actually resolved, and Supervisors review reusable knowledge candidates.

The workflow is deliberately human-controlled. A model suggestion or an operator's resolution attempt does not automatically become curated knowledge. Client feedback is separate from Support Team verification.

## 2. Roles and permissions

| Capability | Supervisor | Support Team | Client |
|---|---|---|---|
| Sign in and view role-specific dashboard | Yes | Yes | Yes |
| Register a Client account | Public registration creates Client role | No | No |
| Create/list Support Team accounts | Yes | No | No |
| View overall ticket queue | Yes | No; assigned tickets only | No; own tickets only |
| Submit a ticket | Not the Client workflow | Not the Client workflow | Yes |
| Assign a ticket to a Support Team member | Yes | No | No |
| Review/confirm category and priority | Yes | Yes, within permitted workflow | No |
| Add or mark a resolution attempt | No | Yes, for assigned tickets | No |
| Verify a resolution | No | Yes, for assigned tickets | No |
| Give resolution feedback | No | No | Yes, for own resolved ticket |
| Approve/reject resolved-ticket knowledge candidate | Yes | No | No |
| Close a ticket | Yes | No | No |

**Important access rules**

- Authenticated API access is required for protected ticket and analysis operations.
- A Client can access only tickets associated with that Client account. A request for another Client's ticket is deliberately returned as not found (404), avoiding disclosure of another customer's record.
- A Support Team member can access and act on tickets assigned to that member. Assignment checks are enforced by backend queries, not only by hiding frontend controls.
- A Supervisor has oversight and assignment permissions but cannot create Support Team resolution attempts or verify them.
- Only a Supervisor can create Support Team accounts and decide pending knowledge candidates.
- Support Team users cannot approve their own knowledge candidates.
- Support Team users cannot close tickets. Only a Supervisor can close a ticket.
- A Client's “not resolved” response reopens the workflow by returning the ticket to In Progress and deactivating the current verified resolution.

## 3. Authentication and session handling

### 3.1 Account creation and sign-in

- `POST /api/auth/register` creates a Client account. Email input is trimmed and normalised to lowercase; password length is validated (8–128 characters).
- `POST /api/auth/login` validates the supplied credentials and returns a bearer access token and public user details.
- `GET /api/auth/me` returns the currently authenticated user.
- `POST /api/auth/support-users` and `GET /api/auth/support-users` are Supervisor-only operations. Supervisors can also activate or deactivate a Support Team account through `PATCH /api/auth/support-users/{user_id}/status`.
- Passwords are stored as password hashes using the configured password-hashing library; plaintext passwords are not stored or returned.
- JWT signing uses the `JWT_SECRET_KEY` environment variable. `ACCESS_TOKEN_EXPIRE_MINUTES` configures token lifetime (60 minutes in the example configuration).
- Do not commit real secrets. Generate a unique secret of at least 32 characters for each environment.

### 3.2 Frontend session behaviour

The frontend API service attaches the bearer token to protected requests. When an API request returns 401, the client clears the expired session and dispatches the session-expiration event. The application listens for that event and redirects the user to the authentication screen.

The API 401 handling is covered by backend security tests. A full browser-based expiry/redirect scenario was not recorded as a completed manual test in this release; keep it on the manual regression checklist below.

## 4. Ticket ownership and assignment

The ticket schema now supports:
- `client_id`: the Client account that owns the ticket.
- `assigned_to`: the Support Team account responsible for handling the ticket.

The ticket submission service accepts the authenticated Client identity and associates the new ticket with that user. The backend derives ownership from the authenticated session rather than trusting a customer identity supplied by the browser.

Supervisors can assign tickets to Support Team members. Support Team ticket lists and detail operations are scoped to the authenticated assignee. Client ticket lists and details are scoped to the authenticated owner.

## 5. Resolution lifecycle

### 5.1 Resolution attempts

An assigned Support Team member can add a resolution attempt with:
- Root cause
- Resolution steps

Every attempt receives an incrementing attempt number and is retained in `ticket_resolutions`. An attempt can be marked unsuccessful with notes, or verified with verification notes. Historical attempts are not overwritten when a later attempt is created.

### 5.2 Supervisor approval and Client feedback

Support Team verification submits an actual current-ticket resolution for Supervisor review; it does not itself mark the resolution verified or the ticket Resolved.

1. Support Team records root cause and resolution steps in `ticket_resolutions`.
2. The Support Team submits verification notes. A pending candidate is created in `resolved_ticket_knowledge`; the ticket remains Open/In Progress and no embedding is generated.
3. A Supervisor reviews the actual resolution. Rejection requires a reason, marks the attempt unsuccessful, and leaves the ticket unresolved so another attempt can be recorded.
4. Approval generates or reuses the 384-dimensional embedding, copies the approved content and approval metadata into `approved_ticket_resolutions`, marks the resolution verified/current, and changes the ticket status to `Resolved`.
5. The Client may confirm the resolution. If the Client reports that it is not resolved, the ticket returns to `In Progress` and the current resolution is deactivated. The historical attempt and approved record remain auditable, but the inactive resolution is excluded from retrieval.

A database partial unique index enforces at most one current verified resolution per ticket. A check constraint prevents an unverified attempt from being marked current.

### 5.3 Separate historical recommendations and resolution knowledge

Ticket Details displays Accept and Decline for each historical recommendation:
- A curated Knowledge Base result is identified by its issue ID.
- An approved ticket-resolution result includes its source ticket and source resolution identifiers.
- The decision is saved to `ticket_resolution_feedback`, together with the current ticket, source, acting user and timestamps.
- Repeated decisions upsert the same current-ticket/source pair, preventing duplicate feedback rows.
- Accept means the historical solution is guidance only; it does not resolve the current ticket or create a knowledge candidate.
- Decline records that the recommendation was not used; it does not modify the current ticket.

The two retrieval corpora are `knowledge_base` (the existing curated corpus) and `approved_ticket_resolutions` (Supervisor-approved actual resolutions). Retrieval queries them independently and combines/ranks their results. `resolved_ticket_knowledge` remains the Supervisor review queue, and `ticket_resolution_feedback` is an audit/feedback table, not a retrieval corpus. The curated `knowledge_base` is not modified by this workflow.

## 6. API route reference

All routes below are mounted under `/api`.

### Authentication

| Method | Route | Access |
|---|---|---|
| POST | `/auth/register` | Public; creates Client |
| POST | `/auth/login` | Public |
| GET | `/auth/me` | Authenticated |
| POST | `/auth/token` | Public; OAuth2 form for Swagger UI |
| POST | `/auth/support-users` | Supervisor |
| GET | `/auth/support-users` | Supervisor |
| PATCH | `/auth/support-users/{user_id}/status` | Supervisor |

### Resolution and knowledge review

| Method | Route | Access |
|---|---|---|
| GET | `/tickets/{ticket_id}/resolutions` | Supervisor; assigned Support Team; owning Client (Client sees current approved resolution only) |
| POST | `/tickets/{ticket_id}/resolutions` | Assigned Support Team |
| POST | `/tickets/{ticket_id}/resolutions/{resolution_id}/unsuccessful` | Assigned Support Team |
| POST | `/tickets/{ticket_id}/resolutions/{resolution_id}/verify` | Assigned Support Team; submits for Supervisor review |
| GET | `/tickets/{ticket_id}/resolution-feedback` | Supervisor; assigned Support Team | Read historical recommendation decisions |
| POST | `/tickets/{ticket_id}/resolution-feedback` | Supervisor; assigned Support Team | Accept/Decline historical recommendation |
| POST | `/tickets/{ticket_id}/client-resolution-feedback` | Owning Client |
| GET | `/knowledge-candidates` | Supervisor |
| POST | `/knowledge-candidates/{candidate_id}/decision` | Supervisor |

Other existing ticket, classification, priority, feedback, bulk-upload and analysis endpoints also received authentication or role restrictions where required. For the complete live route contract, use the route modules and Swagger UI at `/docs`.

## 7. Database changes

The feature adds or extends the following schema:

| Table | Purpose |
|---|---|
| `users` | User identity, password hash, role, active flag and creation time |
| `submitted_tickets` | Client ownership, Support Team assignment and Client resolution-feedback fields |
| `ticket_resolutions` | Append-only resolution attempt history, verification metadata and current-resolution flag |
| `resolved_ticket_knowledge` | Supervisor review queue for actual current-ticket resolutions |
| `approved_ticket_resolutions` | Separate retrieval corpus containing only Supervisor-approved actual resolutions and embeddings |
| `ticket_resolution_feedback` | Accept/Decline audit for historical recommendations; never queried for retrieval |
| `recommendation_feedback` | Adds ticket linkage, rejection reason and acting user metadata |

### Migration sequence

| Migration | Responsibility |
|---|---|
| `003_user_resolution_workflow.sql` | Creates users, ownership/assignment fields, resolution history, knowledge candidates and feedback columns |
| `004_current_verified_resolution.sql` | Adds `is_current`, backfills the latest verified resolution on first introduction, and adds the unique partial index/check constraint |
| `005_resolution_workflow_compatibility.sql` | Adds compatibility columns idempotently for partially migrated databases |
| `006_existing_schema_alignment.sql` | Aligns an existing schema, validates non-null root causes, and preserves existing foreign-key deletion behaviour |
| `007_separate_resolution_feedback_and_approved_knowledge.sql` | Adds historical recommendation feedback and the separate approved retrieval corpus; backfills only previously approved records and resets unapproved legacy attempts that were prematurely marked verified |

**Deployment caution:** back up the target database and review the migration scripts before applying them. Apply the required migrations in order for the target schema; migration 006 is explicitly marked for review and approval. Do not assume that merging the GitHub PR applies migrations to another database. The migrations intentionally do not clear or replace the curated `knowledge_base` table.

## 8. Automated regression tests

### 8.1 Recorded release test result

<badge>Verified local result</badge>

- Backend test suite: **161 passed** (20 December 2026; `pytest tests -q`, 1.76 seconds).
- Frontend production build: **successful** (`npm run build`).
- GitHub Actions: no workflow run was available for the PR at review time. The local test result is not a GitHub Actions check.

The automated tests use FastAPI's `TestClient`, dependency overrides, and mocked database connections for focused route/security behaviour. They do not replace a production integration test against a separately provisioned database.

### 8.2 Feature-specific test coverage

The following cases are represented in the feature test modules merged in PR #4.

| Test module | Scenario covered | Expected result |
|---|---|---|
| `tests/api/test_auth_api.py` | Client registration normalises email, creates Client role and returns token | 201; stored password is hashed |
| `tests/api/test_auth_api.py` | Valid login | 200; token returned; password hash omitted |
| `tests/api/test_auth_api.py` | Invalid password or inactive account | 401 |
| `tests/api/test_auth_api.py` | Invalid email or too-short password | 422 |
| `tests/api/test_security_api.py` | Valid active-user token | Authenticated user returned |
| `tests/api/test_security_api.py` | Inactive user, expired token or malformed token | 401 |
| `tests/api/test_role_authorization_api.py` | Client attempts to create Support Team account | 403 |
| `tests/api/test_role_authorization_api.py` | Support Team attempts to approve knowledge candidate | 403 |
| `tests/api/test_role_authorization_api.py` | Supervisor attempts to create an operator resolution attempt | 403 |
| `tests/api/test_resolutions_workflow_api.py` | Support Team resolution history status alias | 200; expected status field returned |
| `tests/api/test_resolutions_workflow_api.py` | Client requests another Client's resolution history | 404 |
| `tests/api/test_resolutions_workflow_api.py` | Client attempts to create a resolution attempt | 403 |
| `tests/api/test_resolutions_workflow_api.py` | New attempt while a current verified resolution exists | 409 |
| `tests/api/test_ticket_status_api.py` | Valid status update | 200 |
| `tests/api/test_ticket_status_api.py` | Invalid status, missing ticket, database failure | 422, 404, 500 respectively |
| `tests/api/test_ticket_submission_api.py` | Ticket submission associates authenticated Client ID | 201; ownership comes from session |
| `tests/api/test_ticket_submission_api.py` | Invalid title/description/name or missing email | 422 |
| `tests/unit/test_knowledge_base_retriever.py` | Approved resolved-ticket knowledge is included in retrieval | Unit coverage for retriever integration |

The full test suite also includes the existing AI, ticket, batch, API and knowledge-base regression tests. See the test files in `tests/` for executable assertions and fixtures.

## 9. Manual verification record

The following end-to-end checks were recorded during the local feature verification on 20 December 2026:

| ID | Manual scenario | Observed result |
|---|---|---|
| MAN-01 | Supervisor signs in and opens Supervisor dashboard/tools | Passed |
| MAN-02 | Supervisor creates/manages Support Team user and assigns ticket | Passed |
| MAN-03 | Support Team signs in and sees assigned ticket | Passed |
| MAN-04 | Client signs in and sees own dashboard/tickets | Passed |
| MAN-05 | Client 2 attempts to open Client 1 ticket | Blocked; API returned 404 |
| MAN-06 | Support Team attempts to close a ticket | Blocked; API returned 403 |
| MAN-07 | Supervisor updates an unassigned ticket to In Progress | Passed |
| MAN-08 | Resolution candidate is reviewed and rejected with reason | Passed; candidate status recorded as rejected |
| MAN-09 | Existing curated Knowledge Base is checked after migration workflow | 864 records remained |
| MAN-10 | Browser session-expiry redirect after an actual expired token | Not recorded as completed; remains a manual regression item |

Test records TKT-DD37C051D89348EEB92E03243BB3B1F6 and TKT-7FB6E7A4E43B45FEB84BE0643BB3B1F6 were intentionally left In Progress during verification. They are test evidence, not examples of confirmed production resolutions. Do not mark them resolved/closed merely to make a demo look complete.

## 10. Repeatable verification commands

Run from the repository root in the configured Python environment:

```powershell
pytest tests -q
```

Build the frontend:

```powershell
Set-Location frontend
npm run build
```

For manual API checks, start the backend and open Swagger UI:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs`. Use dedicated test accounts and a non-production database. Do not run destructive test actions against real customer data.

## 11. Release limitations and follow-up checks

- The GitHub PR had no associated Actions workflow run at review time; local test evidence is recorded separately.
- Browser-level expired-session redirect still needs a deliberate manual test with an expired/invalid token.
- Migration scripts must be reviewed and applied separately in each target environment after backup.
- The automated suite uses mocks and dependency overrides for many route tests; run a controlled database-backed integration pass before production deployment.
- Do not claim production deployment, load testing, or production-scale security certification based on this release evidence.

## 12. Documentation maintenance rules

Update this document in the same pull request whenever a change affects:
1. Roles, permissions, ownership, or assignment rules.
2. Authentication, token/session behaviour, or password policy.
3. Resolution attempt states, verification, Client feedback, or ticket status transitions.
4. Knowledge candidate review or retrieval eligibility.
5. Database migrations, constraints, indexes, or foreign keys.
6. Any listed API route or request/response contract.
7. Automated or manual test scenarios and their observed outcomes.

For every new test, record the test module, scenario, expected result and actual result. Only change a result to “passed” after running the relevant test. Keep manual checks clearly labelled as manual; do not mix them with automated test counts. Update the release date and merge commit when a later feature release changes this workflow.

---

## Change log

| Date | Change |
|---|---|
| 20 Dec 2026 | Initial feature implementation, permission matrix, migration record, automated test coverage and manual verification record for PR #4. |
