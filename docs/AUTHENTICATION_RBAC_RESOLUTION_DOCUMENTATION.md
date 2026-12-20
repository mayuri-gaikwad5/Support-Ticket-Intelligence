# Authentication, RBAC and Ticket Resolution Workflow

## 1. Document control

| Field | Value |
|---|---|
| Product | SupportIQ – Support Ticket Intelligence |
| Feature release | Authentication, role-based access control (RBAC), ticket resolution and knowledge review |
| Merged pull request | [PR #4](https://github.com/mayuri-gaikwad5/Support-Ticket-Intelligence/pull/4) |
| Merge strategy | Squash and merge |
| Merge commit | `0d56e826ab1571c6776f795258954729d1bbefb6` |
| Feature branch | `feature/authentication-rbac` |
| Documentation branch | `docs/auth-rbac-resolution-workflow` |
| Documentation status | Initial release record; update with future code/schema/test changes |

This document records the implementation and verification evidence for the authentication, role-based access, ticket resolution, and supervisor knowledge-review workflow. It is intended to be maintained alongside the code.

## 2. Feature objectives

The feature adds authenticated user access and a role-aware support lifecycle. It separates customer-facing actions from support operations and supervisor governance.

The three roles are:

| Role | Responsibilities |
|---|---|
| Supervisor | Oversees tickets and support users; assigns tickets; manages ticket status; reviews and approves/rejects resolution knowledge candidates. |
| Support Team | Works on assigned tickets; reviews AI outputs; records resolution attempts; verifies fixes and records verification notes. |
| Client | Registers/signs in; submits tickets; views their own tickets; provides feedback on whether a verified resolution fixed the issue. |

The intended lifecycle is:

1. A client submits a ticket.
2. A supervisor assigns it to a support team member.
3. The assigned support team member investigates and records one or more resolution attempts.
4. The support team member verifies a proposed fix and records verification notes.
5. The client can confirm whether the issue is resolved. Client feedback does not replace support-team verification.
6. A verified resolution can create a knowledge candidate for supervisor review.
7. A supervisor approves or rejects the candidate. Approval does not directly overwrite or insert into the curated knowledge-base corpus.

## 3. Authentication implementation

### 3.1 Account creation and sign-in

Implementation locations:
- `backend/app/api/routes/auth.py`
- `backend/app/core/security.py`
- `frontend/src/pages/AuthPage.jsx`
- `frontend/src/services/api.js`

Implemented behavior:
- Client self-registration creates an account with the `client` role.
- Supervisor-only support-user creation provisions accounts with the `support_team` role.
- Login checks the account and password and issues a signed bearer access token.
- Passwords are stored as password hashes using the configured password-hashing library; plaintext passwords are not returned by the login response.
- Inactive accounts cannot sign in.
- The current-user endpoint resolves the authenticated identity from the token and current database account.
- Email input is normalized to lowercase and validated. Registration enforces the configured name and password length bounds.
- The initial supervisor account is provisioned through the dedicated `backend/app/scripts/create_supervisor.py` script, rather than public client registration.

### 3.2 Token and session handling

- JWT signing uses `JWT_SECRET_KEY`, which must be a unique secret of at least 32 characters.
- `ACCESS_TOKEN_EXPIRE_MINUTES` configures token lifetime (default in the example configuration: 60 minutes).
- Protected API requests send the bearer token.
- A 401 response triggers the frontend session-expiration path: clear the stored session and dispatch the session-expired event so the application can return the user to authentication.
- Secret values must be supplied through environment configuration and must never be committed.

### 3.3 Authentication API

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | Public | Register a Client account |
| POST | `/api/auth/login` | Public | Authenticate and issue access token |
| GET | `/api/auth/me` | Authenticated | Return current user identity |
| POST | `/api/auth/support-users` | Supervisor | Create a Support Team account |
| GET | `/api/auth/support-users` | Supervisor | List Support Team accounts |

## 4. Authorization and ticket access

Authorization is enforced in backend dependencies and route-level ownership/assignment checks. Hiding a frontend control is not treated as an authorization boundary.

Key rules:
- Unauthenticated requests to protected endpoints are rejected.
- Supervisor-only operations include support-user administration, assignment/oversight actions, and knowledge-candidate decisions.
- Support Team resolution operations are limited to tickets assigned to the acting support user.
- Clients can access only their own tickets and the client-facing resolution/feedback information for those tickets.
- Client identity for a submitted ticket is derived from the authenticated account, not trusted from client-supplied customer identity fields.
- Support Team members cannot perform supervisor-only knowledge approval or ticket-closing actions.
- Clients cannot create support accounts, record resolution attempts, or access another client's ticket.
- Ticket status transitions are role constrained. Support Team cannot manually set a ticket to Resolved; a resolution must pass through the verification workflow. Closing a ticket is a supervisor responsibility.

The API should return a not-found response for a ticket outside the caller's permitted scope where implemented, avoiding disclosure of another customer's ticket existence.

## 5. Resolution workflow implementation

Implementation location: `backend/app/api/routes/resolutions.py`, with the role-aware ticket interface in `frontend/src/pages/TicketDetails.jsx`.

### 5.1 Resolution attempts

Support Team members can record investigation outcomes containing:
- Root cause
- Resolution steps
- Attempt sequence/status and associated ticket
- Verification details when the attempt is verified

Attempts are retained as history. A subsequent attempt does not erase the earlier investigation record.

### 5.2 Verification and current resolution

- Support Team verification requires verification notes.
- Only the assigned Support Team member can perform the relevant resolution actions for that ticket.
- A verified resolution is marked as the current verified resolution.
- A partial unique index enforces at most one current verified resolution per ticket.
- A new attempt is blocked while a current verified resolution is active; the client feedback workflow can indicate that the issue remains unresolved and allow work to continue.
- The verified workflow updates the ticket to Resolved.
- Client feedback is recorded separately. If the client reports that the issue is not resolved, the workflow deactivates the current resolution and returns the ticket to In Progress for further work.
- Client confirmation is not a substitute for the Support Team's verification responsibility.

### 5.3 Knowledge candidate governance

A verified resolution can produce a searchable knowledge candidate. The candidate is deliberately separate from the curated `knowledge_base` table.

- Support Team members cannot approve their own knowledge candidates.
- Supervisor review can approve or reject a candidate.
- A rejection requires a reason.
- Approved resolved-ticket knowledge is included by the retrieval implementation only through the approved/current verified resolution query.
- Approval does not silently mutate or replace the existing curated knowledge-base records.

This separation preserves review provenance and prevents unreviewed ticket content from becoming trusted reference material.

## 6. Database changes and migration procedure

Migrations delivered with the feature:

| Migration | Purpose |
|---|---|
| `003_user_resolution_workflow.sql` | Creates user/account structures and adds ticket ownership, assignment, resolution history, knowledge-candidate and feedback structures. |
| `004_current_verified_resolution.sql` | Adds current-resolution semantics, backfills the current verified record where applicable, and enforces uniqueness for one current verified resolution per ticket. |
| `005_resolution_workflow_compatibility.sql` | Adds compatibility fields in an idempotent manner for supported schema states. |
| `006_existing_schema_alignment.sql` | Aligns existing installations with required resolution and client-feedback columns/constraints; validates required root-cause data before enforcing non-null. |

### Migration safety requirements

1. Take and validate a database backup before applying migrations.
2. Review the SQL against the target database schema and data.
3. Apply migrations in numeric order: 003, 004, 005, 006.
4. Stop if a migration reports an error; do not proceed to later migrations until the cause is understood.
5. Verify indexes, constraints, foreign keys, and application behavior after migration.
6. Preserve existing curated `knowledge_base` records. These migrations are not intended to clear or rebuild that corpus.
7. Validate the procedure against a backup/staging database before any production deployment.

The project work recorded a successful local application/validation of migration 006 in pgAdmin. The repository migration files are included in the merged feature. This statement does not claim that every deployment environment has applied the migrations.

## 7. Automated test coverage

### 7.1 Recorded test result

The feature branch test run recorded:

| Check | Recorded result |
|---|---|
| Backend automated test suite | **161 passed** |
| Frontend production build | **Successful** |
| GitHub Actions checks on PR #4 | No workflow runs were configured/returned; this is not a CI pass |

The 161-test result was run locally on the feature branch before merge. It should not be represented as a post-merge run unless the suite is rerun against the merged checkout.

### 7.2 Feature-specific automated scenarios

The following scenarios are represented in the feature test additions and related route/security tests. Test names and assertions in the repository are the authoritative detailed specification.

| Area | Test scenario | Expected result |
|---|---|---|
| Registration | Valid client registration | 201 response, client role, access token; normalized email and hashed password persisted |
| Registration | Invalid email | 422 validation response |
| Registration | Password shorter than minimum | 422 validation response |
| Login | Valid credentials | 200 response and access token |
| Login | Incorrect password | 401 response |
| Login | Inactive account | 401 response |
| JWT | Valid token for active account | Current user is resolved |
| JWT | Inactive account token | 401 response |
| JWT | Expired token | 401 response |
| JWT | Malformed token | 401 response |
| RBAC | Client attempts to create Support Team account | 403 Forbidden |
| RBAC | Support Team attempts to approve knowledge candidate | 403 Forbidden |
| RBAC | Supervisor attempts to create an operator resolution attempt | 403 Forbidden |
| Ticket ownership | Client requests another client's resolution history | 404 Not Found |
| Resolution role | Client attempts to create resolution attempt | 403 Forbidden |
| Resolution state | Support Team attempts another attempt while current verified resolution is active | 409 Conflict |
| Resolution history | Support Team reads resolution history | Response exposes the resolution status field expected by the API |
| Ticket status | Non-terminal status update | In Progress update succeeds for an authorized actor |
| Knowledge retrieval | Curated and approved resolved-ticket knowledge are retrieved separately and ranked | Approved resolved-ticket candidates can be included without merging them into the curated table |

### 7.3 Existing regression coverage

The full backend suite also exercises existing SupportIQ behavior, including ticket submission/listing/details, classification, sentiment, priority, summaries, knowledge-base recommendations/feedback, accepted resolutions, ticket status, bulk-upload batches, and related API behavior. The 161-pass result includes the suite as it existed on the feature branch at the time of the run.

### 7.4 Manual end-to-end checks recorded

The following role-based flows were manually exercised during development:

| Role / scenario | Observed result |
|---|---|
| Supervisor sign-in and dashboard | Verified |
| Supervisor tools and support-user administration | Verified |
| Support Team sign-in and dashboard | Verified |
| Support Team access to an assigned ticket | Verified |
| Client sign-in and dashboard | Verified |
| Client view of own tickets and resolution feedback | Verified |
| Client 2 attempts to access Client 1 ticket | Rejected with 404 |
| Support Team attempts to close a ticket | Rejected with 403 |
| Supervisor updates an unassigned ticket to In Progress | Verified |
| Knowledge candidate review | Candidate rejection flow verified; candidate remained separate from curated KB |

Manual browser verification of the complete expired-token redirect path was not completed at the time of this record. The API 401 handling is implemented, but the browser redirect should remain an explicit regression check.

### 7.5 Test data cautions

Development records used during manual checks must not be treated as successful customer resolutions. In particular, tickets 10 and 11 were intentionally left In Progress; do not mark them Resolved or Closed merely to make a demo appear complete. A knowledge candidate was rejected because client success had not been established. The curated knowledge base was recorded as containing 864 records and was preserved during this work.

## 8. Reproduction commands

Run from the repository root, using the project's configured Python environment:

```powershell
# Activate the virtual environment if it is not already active
.\.venv\Scripts\Activate.ps1

# Run the backend test suite
pytest tests -q

# Build the frontend
cd frontend
npm run build
```

For a repeatable release record, capture:
- Git commit SHA and branch
- Python and Node versions
- Exact test command and full pass/fail summary
- Frontend build output
- Database migration versions applied and target environment
- Any skipped, flaky, or manually verified scenarios

## 9. Known limitations and follow-up verification

- The PR had no GitHub Actions workflow runs; configure CI to run backend tests and frontend build on pull requests.
- Rerun the backend test suite and frontend build from the merged `main` checkout to establish post-merge evidence.
- Manually test browser behavior for an expired/invalid token, including token clearing and redirect to login.
- Validate all migrations 003–006 in sequence on a disposable database restored from backup, then validate the target environment before release.
- Test concurrent resolution verification attempts to confirm the database uniqueness constraint and API error handling behave as expected.
- Test the complete client feedback loop in a fresh end-to-end scenario: verified resolution → client says unresolved → current resolution deactivated → ticket returns to In Progress → new attempt can be recorded.
- Add CI and, where practical, integration tests against PostgreSQL. Mock-based API tests do not replace database integration testing.

## 10. Maintenance checklist

Update this document whenever authentication, role permissions, ticket ownership, resolution states, migrations, API contracts, or test coverage changes.

- [ ] Update the role-permission matrix when a permission changes.
- [ ] Update endpoint tables when routes, methods, payloads, or response codes change.
- [ ] Document every new migration and its ordering/safety requirements.
- [ ] Add automated test scenarios for new authorization and state-transition rules.
- [ ] Record actual test/build results with date and commit SHA; do not copy old results forward.
- [ ] Record manual checks separately from automated tests.
- [ ] Reassess known limitations and mark them resolved only after evidence is collected.
- [ ] Preserve the separation between supervisor-approved resolved-ticket knowledge and the curated knowledge base unless an explicitly reviewed design changes it.

## 11. Source map

| Concern | Source |
|---|---|
| Authentication endpoints | `backend/app/api/routes/auth.py` |
| JWT, password hashing, role dependencies | `backend/app/core/security.py` |
| Initial supervisor setup | `backend/app/scripts/create_supervisor.py` |
| Resolution and knowledge candidate endpoints | `backend/app/api/routes/resolutions.py` |
| Ticket access and role-aware API behavior | `backend/app/api/routes/tickets.py` and other protected route modules |
| Frontend authentication | `frontend/src/pages/AuthPage.jsx` |
| API token and 401 handling | `frontend/src/services/api.js` |
| Role-aware ticket experience | `frontend/src/pages/TicketDetails.jsx` |
| Database migrations | `database/migrations/003_user_resolution_workflow.sql` through `006_existing_schema_alignment.sql` |
| Automated tests | `tests/` (authentication, security, RBAC, resolution, ticket and regression tests) |

---

**Maintenance rule:** This is a versioned engineering record, not a claim that all deployment environments are configured identically. Confirm current source, schema, and test evidence before using it as a release checklist.
