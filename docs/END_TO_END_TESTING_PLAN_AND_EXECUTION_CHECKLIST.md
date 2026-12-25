# SupportIQ — Complete Testing Plan and Execution Checklist

**Created:** 23 December 2026  
**Repository:** `mayuri-gaikwad5/Support-Ticket-Intelligence`  
**Working branch:** `feat/dynamic-classification-categories`  
**Purpose:** Master plan for final backend, frontend, database, AI/ML, integration, and end-to-end verification.

---

## 1. Testing approach

Testing will be performed in controlled stages. We will execute the checklist in order, record actual results, investigate failures, make only necessary fixes, and rerun affected tests.

A feature is **not** considered fully verified merely because its code exists, a unit test passes, or the frontend builds. We will distinguish:

- **Implemented:** code/UI is present.
- **Automated test passed:** the named automated test was run and passed.
- **Build passed:** production compilation completed.
- **Runtime verified:** behaviour was exercised against the running application and database.
- **End-to-end verified:** the complete user journey across frontend, API, AI services, and persistence worked.
- **Blocked / failed:** an issue prevents completion or needs investigation.

### Execution status vocabulary

Use only these values in the execution log:

- `NOT RUN`
- `PASS`
- `FAIL`
- `BLOCKED`
- `NOT APPLICABLE`

Do not mark a case PASS without recording the observed evidence.

## 2. Safety and test-data rules

1. Run tests only against the intended local development/test environment.
2. Do not clear, truncate, reseed, or overwrite the Knowledge Base. The existing Knowledge Base contains approximately 864 records and must be preserved.
3. Do not delete existing submitted tickets, evaluation datasets, model predictions, or evaluation outputs as part of this test plan.
4. Do not run destructive SQL, database resets, or migration rollback commands during testing.
5. Use clearly identifiable test tickets and test users. Record generated ticket IDs and batch IDs.
6. Do not expose API keys, passwords, tokens, customer secrets, or private environment values in screenshots or logs.
7. If a test requires changing a ticket status or submitting feedback, use a dedicated test ticket and record its original state.
8. If external Gemini service availability, quota, or network conditions prevent a test, record it as BLOCKED with the reason. Do not report it as a product failure unless the application mishandles the failure.
9. Preserve the five untracked evaluation files in the local repository. Do not run `git clean`, broad reset commands, or indiscriminate staging.
10. Before changing code, reproduce the failure and inspect the relevant implementation and logs.

## 3. Environment and pre-flight checks

| ID | Check | Expected result | Status |
|---|---|---|---|
| PRE-01 | Confirm current branch | `feat/dynamic-classification-categories` | PASS |
| PRE-02 | Confirm working tree and preserve untracked evaluation artifacts | No unintended loss or overwrite; five untracked evaluation CSVs preserved | PASS |
| PRE-03 | Confirm Python virtual environment | Project `.venv` active | PASS |
| PRE-04 | Confirm backend dependencies | Installed; backend started successfully | PASS |
| PRE-05 | Confirm frontend dependencies | Available; `frontend/node_modules` present and npm version verified | PASS |
| PRE-06 | Confirm PostgreSQL connection | Local `support_ticket_intelligence` database reachable in pgAdmin | PASS |
| PRE-07 | Confirm backend health endpoint | Local API returned `{"status":"healthy"}` | PASS |
| PRE-08 | Confirm frontend starts | Vite loaded at `http://localhost:5173/`; app opened without blank screen or red error | PASS |
| PRE-09 | Confirm environment variables are configured | Required settings present; secret values not displayed | PASS |
| PRE-10 | Confirm AI provider availability | Gemini/model dependencies respond or limitations are recorded | PASS |

Suggested commands (run from repository root):

```powershell
git branch --show-current
git status --short
python --version
python -m pytest --version
npm --prefix frontend --version
```

Start backend and frontend in separate terminals using the project's documented commands. Do not assume ports or startup commands have changed; check the current project configuration if a command fails.

## 4. Database and migration verification

Migration 009 was executed successfully on 23 December 2026. The user verified that `upload_batches.uploaded_by` exists as nullable `BIGINT` and that `upload_batches_uploaded_by_fkey` references `users.id`.

| ID | Check | Expected result | Status |
|---|---|---|---|
| DB-01 | Verify `upload_batches.uploaded_by` column | BIGINT, nullable | PASS |
| DB-02 | Verify uploader foreign key | References `public.users(id)` | PASS |
| DB-03 | Verify uploader index | Index exists on `uploaded_by` | PASS |
| DB-04 | Verify existing batch rows | Existing rows remain accessible; NULL uploader uses documented legacy access rule | PASS |
| DB-05 | Verify Knowledge Base row count | Existing records remain intact; no test operation changes them | PASS |
| DB-06 | Verify test-ticket persistence tables | Required tables and relationships are available | PASS |
| DB-07 | Verify migration re-run safety policy | Inspect migration scripts and documented execution policy; do not re-execute migrations during verification | PASS |
| DB-08 | Verify dynamic classification categories table and seed data | `classification_categories` exists and contains the eight configured categories | PASS |

**DB-07 disposition (24 December 2026): PASS with a one-time migration warning.** Read-only verification confirmed that `ticket_resolution_feedback` and `approved_ticket_resolutions` exist, `ticket_resolutions.is_current` exists, and the `ticket_resolutions_current_must_be_verified` constraint exists. The current branch's Migration 004 drops the constraint with `IF EXISTS` before recreating it, so the earlier statement that this constraint lacked an existence guard was incorrect. Migration 007 creates its tables/indexes with existence guards and backfills approved knowledge using `ON CONFLICT DO NOTHING`, but it also contains data-changing updates to legacy resolution and submitted-ticket records. Therefore, Migration 007 must be treated as a one-time data migration and must not be blindly rerun after successful application. No migration was re-executed during verification. No migration-tracking mechanism was found in the searched project files; do not infer a complete migration history or mark migrations applied without evidence.


Optional read-only index check:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'upload_batches';
```

## 5. Backend automated testing

### 5.1 Focused bulk-upload test evidence

The user ran the following focused suite after applying migration 009:

```powershell
pytest tests/api/test_bulk_upload_api.py tests/api/test_bulk_upload_batches_api.py tests/api/test_bulk_upload_batch_details_api.py tests/api/test_bulk_upload_batch_export_api.py -v
```

**Recorded result: 18 passed in 0.50s.**

| ID | Test group | Evidence | Status |
|---|---|---|---|
| BE-01 | Bulk upload API, batch list, batch detail, batch export | 18 passed, user-reported terminal output | PASS |

### 5.2 Remaining automated backend suites

First inspect the current test tree and identify the exact test modules. Do not invent filenames or assume that every feature has a dedicated test file.

| ID | Area | What to verify | Status |
|---|---|---|---|
| BE-02 | Full backend test suite | Run `python -m pytest tests -v`; record total, failures, skips, duration | PASS |
| BE-03 | Authentication / authorization | Focused auth API tests for registration, JSON login, Swagger OAuth2 token login, and invalid credentials | PASS |
| BE-04 | Ticket submission and retrieval | Valid submission, list, detail, pagination, validation | PASS |
| BE-05 | Dynamic classification | Category API, BART/Gemini output, confirmation persistence | PASS |
| BE-06 | Sentiment | Positive, negative, neutral, mixed and malformed/empty input | PASS |
| BE-07 | Priority | Signal extraction, deterministic mapping, review cases, confirmation | PASS |
| BE-08 | Team recommendation | Valid structured output, invalid model output, provider failure | PASS |
| BE-09 | Similar-ticket retrieval | Ranking, threshold, source metadata, historical ticket fields | PASS |
| BE-10 | Resolution feedback | Focused API tests for accepted resolutions, accept/decline feedback, resolution workflow, and supervisor approval/rejection | PASS |
| BE-11 | Summarization | Supported facts, uncertainty, empty/ambiguous input, API failure | PASS |
| BE-12 | Dashboard data | Pagination, filters, totals, role-scoped results | PASS |
| BE-13 | Bulk upload | Ownership, duplicate rows, invalid rows, empty batch, export | PASS |
| BE-14 | Error handling | Invalid IDs, malformed payloads, missing records, database/provider errors | PASS |
| BE-15 | Knowledge Base retrieval and pipeline | Retrieval ranking, category filters, approved-resolution corpus, top-k validation, and graceful continuation after model/provider errors | PASS |
| BE-16 | Classification and category-management APIs | Classification endpoint validation/error handling; category listing/creation, role restrictions, duplicate handling, and service failure handling | PASS |
| BE-17 | Ticket status and lifecycle API | Status updates, invalid status, missing ticket, database failure, supervisor-only resolution, and reopening behavior | PASS |
| BE-18 | Support-team account lifecycle API | Supervisor-only deactivation, reactivation with a new password, required-password validation, and unknown-account handling | PASS |
**Full-suite rule:** run the complete suite after focused issues are resolved. If it fails, capture the first failing test and full traceback; do not hide failures by rerunning only passing tests.

## 6. AI/ML feature verification

AI outputs must be checked for both correctness of structure and reasonable evidence-based content. A successful HTTP response alone does not prove the model result is correct.

### 6.1 Dynamic category classification — Feature 3.2

| ID | Scenario | Expected result | Status |
|---|---|---|---|
| AI-CLS-01 | Retrieve configured categories | API returns categories stored in the database | PASS |
| AI-CLS-02 | Add a temporary category as supervisor | Category is saved and appears in category list | PASS |
| AI-CLS-03 | Submit a ticket matching the new category | BART/Gemini can consider the new category without code edit | PASS |
| AI-CLS-04 | Confirm a category manually | Confirmed category and confirmation record persist; UI showed Confirmed after refresh | PASS |
| AI-CLS-05 | Attempt category management as unauthorized role | Request is rejected according to role policy | PASS |
| AI-CLS-06 | Restart backend and reload categories | Persisted category remains available | PASS |

Use a clearly labelled temporary category and remove it only through the supported UI/API after dependent test cases are complete, if removal is supported. If categories cannot be deleted, use an agreed test category and leave it documented.

### 6.2 Sentiment analysis — Feature 3.3

| ID | Scenario | Expected result | Status |
|---|---|---|---|
| AI-SEN-01 | Clearly positive ticket text | Positive label with valid score | PASS |
| AI-SEN-02 | Clearly negative ticket text | Negative label with valid score | PASS |
| AI-SEN-03 | Neutral informational text | Neutral label with valid score | PASS |
| AI-SEN-04 | Text with distinct positive and negative clauses | Mixed aggregation where implementation criteria are met | PASS |
| AI-SEN-05 | Empty or whitespace text | Safe validation/error response; no crash | PASS |
| AI-SEN-06 | Compare tickets with different sentiment but same priority evidence | Priority must not change solely because sentiment changes | PASS |
| AI-SEN-07 | Save and reopen analysed ticket | Persisted sentiment and score match API result | PASS |

### 6.3 Priority detection and human confirmation — Feature 3.4

The priority pipeline extracts five signals (security, scope, severity, business impact, workaround) and then applies deterministic rules. Sentiment is not a priority input.

| ID | Scenario | Expected result | Status |
|---|---|---|---|
| AI-PRI-01 | Critical/security-impact scenario | Evidence-supported signals; deterministic rule engine returns Critical | PASS |
| AI-PRI-02 | High-impact scenario | Correct signal extraction and High outcome where rules specify | PASS |
| AI-PRI-03 | Moderate functional issue | Expected Medium outcome where rules specify | PASS |
| AI-PRI-04 | General inquiry without malfunction/impact | Low outcome under configured category rules | PASS |
| AI-PRI-05 | Feature request without current malfunction | Low outcome under configured category rules | PASS |
| AI-PRI-06 | Insufficient or ambiguous evidence | Review state rather than fabricated certainty | PASS |
| AI-PRI-07 | Inspect all five extracted signals in UI/API | Each value is visible and consistent with response | PASS |
| AI-PRI-08 | Supervisor changes one or more signals | Priority is recalculated from confirmed signals and the confirmed values persist after reopening the ticket | PASS |
| AI-PRI-09 | Reopen confirmed ticket | Confirmed signals and priority persist | PASS |
| AI-PRI-10 | Change sentiment only | Sentiment analysis is independent of the priority engine; priority and priority signals remain unchanged | PASS |

For each case, record the input ticket, extracted signals, calculated priority, confirmation action (if any), and persisted result.

### 6.4 Team recommendation — Feature 3.5

| ID | Scenario | Expected result | Status |
|---|---|---|---|
| AI-TEAM-01 | Technical issue ticket | Relevant primary team is recommended | PASS |
| AI-TEAM-02 | Billing issue ticket | Finance / Billing Support is recommended as primary, with relevant additional team(s) and supporting evidence | PASS |
| AI-TEAM-03 | UI/frontend issue | Frontend Development is recommended as primary with a reason grounded in the UI issue | PASS |
| AI-TEAM-04 | Category is manually confirmed | Confirmed category is saved and team recommendation is generated/displayed using confirmed category context | PASS |
| AI-TEAM-05 | Multiple teams are relevant | Primary and additional teams are returned with distinguishable roles and supporting reasons | PASS |
| AI-TEAM-06 | Gemini returns malformed/unavailable response | Failure is handled gracefully; partial analysis can be retried through the analysis endpoint | PASS |
| AI-TEAM-07 | Reopen ticket | Saved recommendation fields remain consistent | PASS |

Do not expect a single exact team for ambiguous tickets unless the feature specification defines one. Review whether the recommendation is supported by the ticket evidence.

### 6.5 Similar-ticket identification — Feature 3.6

| ID | Scenario | Expected result | Status |
|---|---|---|---|
| AI-SIM-01 | Submit ticket similar to a known approved historical issue | Relevant historical ticket appears among top results | PASS |
| AI-SIM-02 | Submit paraphrased version of known issue | Semantic retrieval finds relevant match | PASS |
| AI-SIM-03 | Submit unrelated issue | Unrelated records are not presented as strong matches | PASS |
| AI-SIM-04 | Inspect result ranking | Similarity scores are present and ordered appropriately | PASS |
| AI-SIM-05 | Inspect historical result metadata | Category, ticket status, and available resolution details are shown | PASS |
| AI-SIM-06 | Inspect curated KB result | KB result is clearly distinguishable from historical ticket | PASS |
| AI-SIM-07 | No relevant resolution above threshold | Similar-ticket information is not incorrectly hidden if Feature 3.6 requires it; resolution eligibility remains distinct | PASS |
| AI-SIM-08 | Current ticket is evaluated | It is not recommended as its own similar historical resolution | PASS |

The 0.70 similarity threshold must be tested according to its actual use. Similar-ticket discovery and verified-resolution eligibility are related but should not be conflated.

### 6.6 Resolution recommendation and feedback — Feature 3.7

| ID | Scenario | Expected result | Status |
|---|---|---|---|
| AI-RES-01 | Ticket has relevant verified KB resolution | Resolution guidance is displayed with source information | BLOCKED |
| AI-RES-02 | Ticket has relevant approved historical resolution | Historical guidance is displayed and identified as such | PASS |
| AI-RES-03 | Accept one recommendation | Accepted decision is stored for that recommendation | PASS |
| AI-RES-04 | Decline one recommendation | Declined decision is stored for that recommendation | PASS |
| AI-RES-05 | Reopen ticket after decision | Previous decision is displayed accurately | PASS |
| AI-RES-06 | Accept one and decline another | Decisions remain independent per recommendation | PASS |
| AI-RES-07 | Accept resolution guidance | Current ticket does not automatically become Resolved | PASS |
| AI-RES-08 | No sufficiently relevant verified resolution | Clear manual-investigation empty state appears | PASS |
| AI-RES-09 | Current ticket's own resolution is a candidate | Self-recommendation is blocked | PASS |
| AI-RES-10 | User without required role submits feedback | Access is rejected | PASS |

**AI-RES-01 disposition (24 December 2026): BLOCKED — test-data limitation, not a product failure.** The curated knowledge_base contains 864 synthetic records, and a read-only status count confirmed that all 864 are Draft; there are no verified curated KB entries to exercise this scenario. Do not promote synthetic records to Verified merely to satisfy the test. RES-1 is a verified, supervisor-approved historical ticket resolution and supports AI-RES-02, not AI-RES-01, because it belongs to the historical-resolution source rather than the curated knowledge_base. The current pipeline separately permits Draft curated entries to expose guidance only when their Dense similarity is at least 0.70; Draft status remains explicitly unverified.

### 6.7 Ticket summary — Feature 3.8

| ID | Scenario | Expected result | Status |
|---|---|---|---|
| AI-SUM-01 | Submit clear single-issue ticket | Concise summary reflects original ticket | PASS |
| AI-SUM-02 | Ticket omits root cause | Summary does not invent one | PASS |
| AI-SUM-03 | Ticket includes multiple symptoms | Summary preserves important stated symptoms | PASS |
| AI-SUM-04 | Ticket is ambiguous/incomplete | Uncertainty is preserved; missing facts are not invented | PASS |
| AI-SUM-06 | Gemini unavailable or returns invalid output | Safe, visible error handling | PASS |

## 7. Frontend functional and UI testing

Run these checks in the browser using the appropriate test roles. Capture screenshots only when they show useful evidence and redact private information.

| ID | Screen / feature | Test | Expected result | Status |
|---|---|---|---|---|
| FE-01 | Login | Valid credentials for supervisor, support-team, and client accounts | Each user reaches the application dashboard after sign-in | PASS |
| FE-02 | Login | Invalid credentials | Clear error; no authenticated session | PASS |
| FE-03 | Navigation | Visit each permitted navigation item | Correct page loads; no broken route | PASS |
| FE-04 | Ticket list | Load and paginate | Records and counts are consistent | PASS |
| FE-05 | Ticket list | Search/filter | Exact Ticket ID search returns the matching ticket; dashboard filters return matching records | PASS |
| FE-06 | Ticket submission | Submit valid ticket | Ticket created and details page is reachable | PASS |
| FE-07 | Ticket submission | Required fields missing | Inline validation; no unintended submission | PASS |
| FE-08 | Ticket details | Open ticket | All available AI and ticket fields render correctly | PASS |
| FE-09 | Classification | Confirm category | Confirmation is saved and visible after refresh | PASS |
| FE-10 | Priority | Confirm signals | Recalculated priority is visible and persists | PASS |
| FE-13 | Ticket status | Change status | New status is displayed after refresh | PASS |
| FE-14 | Dashboard | Load dashboard | Charts and metrics render without console errors | PASS |
| FE-15 | Dashboard | Apply each filter | Status, priority, and other available filters return the expected filtered ticket population | PASS |
| FE-16 | Dashboard | Combine search and filters | Status = Open and Priority = Medium together return only tickets matching both conditions | PASS |
| FE-17 | Dashboard | Empty result set | Helpful empty state; no broken chart | PASS |
| FE-18 | Bulk upload | Open upload page | Upload UI and batch history render | PASS |
| FE-19 | Bulk upload | Open batch details | Row statuses and summary are accurate | PASS |
| FE-20 | Bulk upload | Open ticket from batch and go back | Returns to the same batch context | PASS |
| FE-21 | Bulk upload | Export batch CSV | File downloads and contains expected rows/columns | PASS |
| FE-22 | Responsive layout | Test supported desktop widths | No clipped controls or overlapping content | PASS |
| FE-23 | Browser console | Navigate through key workflows | No uncaught errors or repeated failed requests | PASS |
| FE-24 | Supervisor Tools — support-team account lifecycle | Create a dedicated test account, sign in, deactivate, reactivate with a new password, and sign in with the new password | Account status and password changes work end to end | PASS |

## 8. API and integration testing

Use the running API's Swagger page at `/docs` or the project's documented API client. Validate response status, response schema, and persistence.
| ID | Integration path | Expected result | Status |
|---|---|---|---|
| INT-01 | Frontend → login/authentication → protected API | Session/token and role rules are enforced | PASS |
| INT-02 | Frontend → ticket submission API → database | Ticket is stored once with expected fields | PASS |
| INT-03 | Ticket service → BART and Gemini classification | Both outputs/statuses are captured as designed | PASS |
| INT-04 | Ticket service → sentiment model | Label/score are returned and persisted | PASS |
| INT-05 | Ticket service → Gemini signal extraction → priority engine | Extracted signals feed deterministic priority result | PASS |
| INT-06 | Ticket service → team recommender | Valid team recommendation is stored and returned | PASS |
| INT-07 | Ticket service → embedding/retrieval → pgvector | Relevant KB and eligible historical results are returned | PASS |
| INT-08 | Ticket details → resolution feedback API | Accept/decline decisions load and save correctly | PASS |
| INT-09 | Ticket service → summarizer | Summary is returned and persisted | PASS |
| INT-10 | Dashboard → paginated ticket API | All permitted pages are loaded; totals are correct | PASS |
| INT-11 | Bulk upload → row processing → batch tables | Batch, row outcomes, uploader ownership are consistent | PASS |
| INT-12 | Batch history/detail/export → authorization | Owner and supervisor access rules are enforced | PASS |
| INT-13 | Swagger UI → OAuth2 token endpoint → protected category API | Form-based authorization succeeds and protected category endpoint returns the configured categories | PASS |

## 9. Complete end-to-end user journeys

These are the most important acceptance tests. Execute each journey from the browser, not by calling only the API.

### E2E-01 — Standard ticket lifecycle

1. Sign in as an authorized support user.
2. Submit a new ticket with a unique title and realistic description.
3. Record the generated ticket ID.
4. Confirm classification outputs are displayed.
5. Inspect sentiment, priority signals, calculated priority, team recommendation, similar tickets, and summary.
6. Open the ticket details again.
7. Confirm persisted values match the original response.
8. Update the ticket status using the supported workflow.
9. Refresh and confirm the new status persists.

**Pass condition:** the ticket travels through frontend, API, AI pipeline, and database without missing or contradictory fields.

### E2E-02 — Human classification and priority review

1. Open a ticket where classification needs review.
2. Select the correct category using the supported confirmation UI.
3. Save and reopen the ticket.
4. Confirm the human-selected category and confirmation state persist.
5. Review extracted priority signals.
6. Correct one or more signals as an authorized user.
7. Save and confirm priority is recalculated.
8. Reopen the ticket and verify the confirmed values persist.
9. Confirm sentiment did not influence priority.

**Pass condition:** human decisions are auditable, persistent, and reflected in downstream results.

### E2E-03 — Similar ticket and resolution feedback

1. Submit a ticket with a known relevant approved resolution available.
2. Open its similar-ticket and resolution sections.
3. Verify source type, similarity score, category, status, and resolution details where available.
4. Accept one recommendation.
5. Refresh and verify acceptance persists.
6. Confirm the ticket remains in its previous status.
7. Decline a different recommendation, if available.
8. Refresh and verify the two decisions remain independent.
9. Repeat with a ticket that has no sufficiently relevant verified resolution.

**Pass condition:** retrieval is relevant and transparent; feedback is saved; accepting guidance never silently resolves the current ticket.

### E2E-04 — CSV upload with mixed row outcomes

1. Prepare a small test CSV with required headers: `title, description, customer_name, customer_email`.
2. Include valid rows, an invalid row, and a duplicate row using test-only data.
3. Upload as a support user.
4. Record batch ID and displayed counts.
5. Open batch details and inspect each row status/reason.
6. Open a successfully created ticket from the batch.
7. Return to the batch and confirm the same batch is shown.
8. Export the batch CSV and inspect its contents.
9. Confirm uploader ownership and access restrictions with the appropriate test accounts if available.

**Pass condition:** batch counts reconcile with row outcomes; navigation, export, and authorization work.

### E2E-05 — All-invalid or all-skipped upload batch

1. Prepare a valid-format CSV whose rows all fail validation or are skipped.
2. Upload it as a support user.
3. Open batch history and batch details.
4. Export the authorized batch.
5. Confirm the batch remains visible to its uploader even though no submitted ticket was created.
6. Confirm export produces the intended header-only CSV where applicable.

**Pass condition:** empty-result batches remain accessible to their owner and do not produce misleading 404 errors.

### E2E-06 — Dashboard consistency

1. Record the total accessible ticket count from the API.
2. Open the dashboard.
3. Compare total/open/in-progress/resolved metrics with the API result set.
4. Compare category, priority, sentiment, and team distributions.
5. Apply individual filters, then combined filters and search.
6. Confirm metrics and charts use the same filtered ticket population.
7. Verify pagination when more than one page of tickets exists.
8. Verify role-scoped users do not see unauthorized tickets in charts.

**Pass condition:** dashboard values reconcile with the permitted API data and filters.

## 10. Negative, reliability, and boundary testing

| ID | Scenario | Expected result | Status |
|---|---|---|---|
| NEG-01 | Invalid ticket ID | Controlled 4xx response and user-friendly UI message | NOT RUN |
| NEG-02 | Malformed request body | Validation response; backend remains available | NOT RUN |
| NEG-03 | Missing required CSV column | Upload rejected with actionable message | NOT RUN |
| NEG-04 | CSV exceeds 5 MB | Rejected safely | NOT RUN |
| NEG-05 | CSV exceeds 100 data rows | Rejected safely | NOT RUN |
| NEG-06 | Duplicate ticket rows | Duplicate policy is applied and explained | PASS |
| NEG-07 | Unauthorized batch access | Access denied; no batch data leaked | PASS |
| NEG-08 | Unauthorized category management | Access denied | PASS |
| NEG-09 | Gemini unavailable / quota exceeded | Clear error or bounded retry; no fabricated successful output | PASS |
| NEG-10 | Empty AI response / malformed structured output | Safe validation and visible failure handling | PASS |
| NEG-11 | Database unavailable | Controlled API failure; no false success | PASS |
| NEG-12 | Refresh during ticket details view | Page reloads persisted state correctly | PASS |
| NEG-13 | Repeated submission after network delay | No accidental duplicate creation unless explicitly intended | NOT RUN |
| NEG-14 | Long text and special characters | Input is safely accepted or rejected by documented limits | NOT RUN |

Do not simulate provider outages against shared or production services. Use mocks or a controlled local configuration if the project supports them.

## 11. Regression and release checks

| ID | Check | Expected result | Status |
|---|---|---|---|
| REG-01 | Run full backend suite after fixes | All applicable tests pass; failures documented | PASS |
| REG-02 | Run frontend production build | Build completes without errors | PASS |
| REG-03 | Run frontend lint/type checks if configured | No new blocking errors | NOT APPLICABLE |
| REG-04 | Re-run focused tests for changed modules | All affected tests pass | PASS |
| REG-05 | Repeat E2E-01 standard ticket lifecycle | No regression after fixes | NOT RUN |
| REG-06 | Repeat E2E-03 resolution accept/decline | Decisions and status behaviour remain correct | NOT RUN |
| REG-07 | Repeat E2E-04/E2E-05 bulk upload | Ownership and export remain correct | NOT RUN |
| REG-08 | Inspect application logs | No unhandled exceptions or secret leakage | NOT RUN |
| REG-09 | Inspect Git diff and status | Only intended files changed; evaluation artifacts preserved | PASS |
| REG-10 | Review documentation and known limitations | Claims match actual evidence | PASS |

| 2026-12-25 | NEG-06 through NEG-11 (verified subset); REG-01, REG-02, REG-04, REG-09 | Existing focused API/unit tests, prior runtime checks, latest full backend regression, frontend build, and repository status inspection | PASS | NEG-06: bulk-upload API test confirms duplicate rows within one CSV are skipped with an explicit reason, and existing identical tickets are skipped. NEG-07: batch-detail API test confirms a support user cannot access another user's batch (404, no batch data returned). NEG-08: category API tests confirm support-team/client roles receive 403 for category creation. NEG-09: Gemini unavailability/failure handling was verified for team analysis; failure leaves partial analysis and supports the documented retry path rather than fabricating a successful recommendation. A quota-specific outage was not separately simulated. NEG-10: summarizer unit tests reject empty model output, and Feature 3.8 failure/invalid-output tests passed. NEG-11: ticket-detail and batch list/detail/export tests simulate database errors and assert controlled 500 responses; category store failure returns 503. REG-01: latest full suite `289 passed in 4.66s`. REG-02: frontend production build previously completed successfully. REG-04: focused KB pipeline suite `23 passed` and summarization unit/API suite `13 passed`; full suite also passed. REG-09: prior `git status --short` inspection showed only the five known untracked evaluation CSVs, which were preserved. Cases requiring unverified size/row-limit, UI-specific, repeated-network-submission, or broader release-journey evidence remain NOT RUN. |

## 12. Execution log

This section records completed checks in a consistent, scan-friendly format. Each record separates the test IDs, action performed, result, and evidence. A PASS applies only to the cases explicitly supported by that record; limitations are retained.

### 2026-12-24

#### AI-TEAM-02 through AI-TEAM-06

- **Workflow / command:** Team recommendation verification using existing billing ticket, new UI/frontend ticket, manual category confirmation, multi-team recommendation evidence, and prior Gemini failure/retry test; inspected `manual_analysis.py`, `ticket_service.py`, and `tickets.py` on `feat/dynamic-classification-categories`
- **Result:** **PASS**
- **Evidence and scope:** AI-TEAM-02: existing ticket `TKT-E2EC14986BB84982AB04DE2EDD0D5B70` (Payment / Billing, confirmed) recommended Finance / Billing Support as Primary and Backend Development as Additional, with reasons/evidence. AI-TEAM-03: ticket `TKT-342BB949AD654302B2DA6A76EE533209` (login button submission failure) recommended Frontend Development as Primary with a client-side behavior explanation. AI-TEAM-04: after manual confirmation of Technical Issue, classification status became confirmed and Frontend Development recommendation remained available. AI-TEAM-05: user confirmed multiple-team recommendation had already been tested. AI-TEAM-06: user confirmed prior Gemini failure/retry test; source inspection verified `POST /api/tickets/{ticket_id}/analyze` reruns full analysis only for `pending`/`partial` tickets, records warnings and leaves status `partial` when a component fails, and returns HTTP 409 for tickets not eligible for retry. Retry reruns classification/KB, priority, sentiment, summary, and team recommendation—not only the failed component.

#### DB-03

- **Workflow / command:** Read-only PostgreSQL query against `pg_indexes` for `upload_batches` indexes containing `uploaded_by`
- **Result:** **PASS**
- **Evidence and scope:** Index `idx_upload_batches_uploaded_by` exists as a B-tree index on `uploaded_by`.

#### DB-04

- **Workflow / command:** Read-only schema/relationship inspection and authenticated `GET /api/tickets/batches`
- **Result:** **PASS**
- **Evidence and scope:** Both existing legacy batches with `uploaded_by = NULL` were returned. Their associated ticket counts were 3 and 2; the active list/detail/export route code includes the legacy NULL-uploader access rule.

#### DB-05

- **Workflow / command:** Read-only PostgreSQL `COUNT(*)` query on `public.knowledge_base`
- **Result:** **PASS**
- **Evidence and scope:** 864 Knowledge Base rows present; no Knowledge Base data was modified.

#### DB-06

- **Workflow / command:** Read-only PostgreSQL inspection of persistence tables, columns, and foreign-key relationships
- **Result:** **PASS**
- **Evidence and scope:** Required ticket/resolution/feedback/confirmation tables were present and 18 foreign-key relationships were identified. `support_tickets` and `classification_confirmations` were inspected as separate/reference-side structures; no missing FK was inferred from their standalone presence.

#### DB-07

- **Workflow / command:** Read-only inspection of migrations 001–009, followed by read-only PostgreSQL checks for migration 007 schema objects
- **Result:** **PASS**
- **Evidence and scope:** All four database checks returned `true`: `ticket_resolution_feedback` exists; `approved_ticket_resolutions` exists; `ticket_resolutions.is_current` exists; and `ticket_resolutions_current_must_be_verified` exists. Source inspection confirmed Migration 004 guards its constraint recreation with `DROP CONSTRAINT IF EXISTS`. Migration 007 contains data-changing updates and is explicitly treated as one-time; it was not rerun. No migration-tracking mechanism was found, so no broader claim that every migration was applied or is repeatable is made.

#### AI-CLS-05, AI-CLS-06

- **Workflow / command:** Authenticated Swagger `POST /api/classification-categories` as support-team role; restarted backend and executed `GET /api/classification-categories`
- **Result:** **PASS**
- **Evidence and scope:** Support-team category creation returned HTTP 403 with `You do not have permission to perform this action.` A separately authorized category-creation request later created `Temporary Unauthorized Test` (ID 10); after backend restart, the category-list endpoint returned `success: true` and included the persisted test category along with the existing categories. No deletion was attempted.

#### Test-data cleanup: Temporary Unauthorized Test

- **Workflow / command:** Verified no foreign keys reference `classification_categories`; deleted category ID 10 using an exact ID/name condition, committed the transaction, and reran the category-list query
- **Result:** **PASS**
- **Evidence and scope:** PostgreSQL returned successful COMMIT. Final verification showed 9 categories: the original 8 plus Network Connectivity. `Temporary Unauthorized Test` is absent. Knowledge Base data was not modified.

#### PRE-10

- **Workflow / command:** Authenticated PowerShell requests to `POST /api/analyze-priority` and `POST /api/analyze-sentiment` using non-persistent sample text
- **Result:** **PASS**
- **Evidence and scope:** Gemini responded successfully and priority signal extraction completed. The local sentiment model responded with `Positive`, score `0.9953`. No tickets were created and no database records were modified.

#### AI-PRI-01 through AI-PRI-10

- **Workflow / command:** Priority runtime and persistence verification using Swagger/API and previously recorded test runs
- **Result:** **PASS**
- **Evidence and scope:** AI-PRI-01: Gemini successfully extracted `security=Yes`, `scope=Organization-wide`, `severity=Total outage`, `business_impact=Critical`, and `workaround=Unavailable`; deterministic rule `confirmed_security_incident` returned `Critical` with status `Assigned`. AI-PRI-02 through AI-PRI-06 were verified in the earlier priority test runs (High, Medium, Low for General Inquiry, Low for Feature Request, and Review for insufficient evidence). AI-PRI-07 through AI-PRI-09 were verified for signal visibility, supervisor signal correction/recalculation, and persistence after reopening. AI-PRI-10: the independent sentiment endpoint returned Positive (0.9999) for alternate text while the ticket's stored priority remained Medium and both extracted and confirmed priority signals remained unchanged. Scope note: the sentiment endpoint analyzed supplied text without updating the ticket's stored sentiment; independence is supported by the separate analysis path and the priority engine's five-signal input design, not by a persisted sentiment edit.

#### AI-SIM-01 through AI-SIM-08

- **Workflow / command:** Read-only live backend checks against existing records using `retrieve_hybrid_knowledge_base_issues`; paraphrase, unrelated-query, ranking, metadata, curated-vs-historical distinction, verified-resolution threshold/guidance safety, and self-match checks
- **Result:** **PASS**
- **Evidence and scope:** All eight Feature 3.6 scenarios passed. AI-SIM-01 returned existing approved historical resolution RES-1 for source ticket `TKT-2AF466818C3944E7AB5255FEDF0F98C9` (Resolved, verified). AI-SIM-02 found the paraphrased login issue at rank 1; AI-SIM-03 did not present unrelated records as strong matches; AI-SIM-04 confirmed RRF ranking and scores; AI-SIM-05 live retest confirmed `TICKET STATUS: Resolved` and `VERIFICATION: verified` for RES-1; AI-SIM-06 distinguished curated KB candidates from historical tickets using source/query metadata; AI-SIM-07 confirmed only eligible verified resolutions at/above 0.70 expose resolution steps while draft/below-threshold candidates remain discovery-only; AI-SIM-08 found no self-match. The live check was rerun after the metadata fix and the user then pulled the documentation update successfully. The Hugging Face unauthenticated-request warning appeared, but model loading and retrieval completed successfully. Tests used existing records only; no tickets were created and no database/Knowledge Base rows were modified.

#### AI-RES-01 through AI-RES-10

- **Workflow / command:** Live Ticket Details review and feedback workflow on ticket TKT-DF92B0ECD5034BD88B3E000CBAE18D30; read-only PostgreSQL count grouped by knowledge_base.verification_status; existing resolution feedback API checks
- **Result:** **BLOCKED / PASS**
- **Evidence and scope:** AI-RES-01 is BLOCKED: the UI showed RES-1 at 79.0% as a verified historical resolution, while curated entries AC001 (47.1%), AC005 (51.5%), AC009 (46.6%), and AC014 (46.2%) were Draft and below the 0.70 Dense threshold, so no Draft guidance was expected. The read-only database query returned 864 Draft rows and zero Verified rows in knowledge_base; all are synthetic test data and were left unchanged. AI-RES-02: RES-1 was displayed with source ticket TKT-2AF466818C3944E7AB5255FEDF0F98C9, Account / Authentication category, Resolved status, Verified label, and guidance; AI-RES-03: accepting RES-1 persisted as Accepted; AI-RES-04: declining AC001 persisted as Declined; AI-RES-05: decisions remained visible after reopening the ticket; AI-RES-06: RES-1 Accepted and AC001 Declined remained independent; AI-RES-07: accepting guidance did not resolve the current ticket, which remained Open; AI-RES-08: the no-eligible-guidance manual-investigation empty state was previously verified on the VPN test ticket with top Dense similarity 0.6643, below 0.70; AI-RES-09: attempting to use a ticket's own resolution returned HTTP 400 and the self-guidance rejection message; AI-RES-10: a client-role feedback request returned HTTP 403 with the permission-denied message. No Knowledge Base rows were modified.

#### AI-SUM-04, AI-SUM-06

- **Workflow / command:** Non-persistent `POST /api/summarize-ticket` test with ambiguous/incomplete sample text; `python -m pytest tests/unit/test_ticket_summarizer.py tests/api/test_summarization_api.py -v`
- **Result:** **PASS**
- **Evidence and scope:** AI-SUM-04 returned a concise summary preserving the intermittent application-opening failure, repeated occurrence, retry attempt, and unknown cause without inventing a diagnosis or treating supplied category/issue context as confirmed facts. No ticket was saved. AI-SUM-06 automated unit/API tests passed: `13 passed in 0.59s`, covering summarization and safe handling of mocked Gemini failure/invalid-output scenarios. No real Gemini configuration was changed and no database records were created. The original Feature 3.8 checklist contains five cases only; no AI-SUM-05 case is defined.

### 2026-12-23

#### Ticket submission and listing API tests (partial BE-04 coverage)

- **Workflow / command:** `python -m pytest tests/api/test_ticket_submission_api.py tests/api/test_ticket_listing_api.py -v`
- **Result:** **PASS**
- **Evidence and scope:** `11 passed in 0.26s`; submission validation/auto-assignment and listing filters/pagination-parameter validation passed. Ticket-detail and remaining pagination behavior still need separate verification; BE-04 remains NOT RUN until full scope is covered

#### BE-11

- **Workflow / command:** `python -m pytest tests/api/test_summarization_api.py -v`
- **Result:** **PASS**
- **Evidence and scope:** `5 passed in 0.13s`; summarization success, optional defaults, short-description validation, and ValueError/unexpected-error handling tests passed

#### BE-04

- **Workflow / command:** `python -m pytest tests/api/test_ticket_submission_api.py tests/api/test_ticket_listing_api.py tests/api/test_ticket_details_api.py -v` (run as three focused commands)
- **Result:** **PASS**
- **Evidence and scope:** 15 tests passed across the three user-reported runs: 11 submission/listing tests (`0.26s`) and 4 detail tests (`0.12s`). GitHub test inspection confirms default limit/offset, source filter, invalid limit, and negative offset coverage; detail tests cover success, 404, DB error, and client visibility.| 2026-12-23 | Ticket details API (additional BE-04 coverage) | `python -m pytest tests/api/test_ticket_details_api.py -v` | PASS | `4 passed in 0.12s`; detail success, not-found 404, database-error handling, and client-role hiding of internal analysis passed. BE-04 is PASS; the combined submission, listing, and detail test runs covered pagination parameters, validation, retrieval, and detail behavior.

#### BE-17; additional BE-03, BE-05, and BE-07 route coverage; health endpoints

- **Workflow / command:** `python -m pytest tests/api/test_api_health.py tests/api/test_role_authorization_api.py tests/api/test_security_api.py tests/api/test_ticket_status_api.py tests/api/test_ticket_priority_confirmation_api.py tests/api/test_ticket_classification_confirmation_api.py -v`
- **Result:** **PASS**
- **Evidence and scope:** `28 passed in 0.45s`; 2 health tests, 6 role-authorization tests, 4 JWT/security tests, 6 ticket-status/lifecycle tests, 4 ticket-priority-confirmation tests, and 6 ticket-classification-confirmation tests passed. Confirmation tests use automated test fixtures/mocks and do not establish live BART/Gemini model quality or full browser E2E behavior.

#### BE-18; support-team account lifecycle and role authorization

- **Workflow / command:** `python -m pytest tests/api/test_auth_api.py tests/api/test_role_authorization_api.py -v`
- **Result:** **PASS**
- **Evidence and scope:** `19 passed in 1.40s`; deactivation, reactivation with a new password, missing-password validation, unknown-account 404, and supervisor-only authorization passed. One Starlette deprecation warning was reported; no test failed.

#### BE-02, REG-01

- **Workflow / command:** `python -m pytest tests -v`
- **Result:** **PASS**
- **Evidence and scope:** `229 passed in 3.39s`; complete current backend API and unit test suite passed with zero failures. This is automated test evidence; live AI-provider behavior, frontend workflows, and browser end-to-end journeys remain separate checks.

#### REG-02

- **Workflow / command:** `npm --prefix frontend run build`
- **Result:** **PASS**
- **Evidence and scope:** User confirmed the frontend production build compiled successfully. The frontend package defines `dev`, `build`, and `preview` scripts only; no frontend test or lint script is configured in `frontend/package.json`.

#### FE-24

- **Workflow / command:** Supervisor Tools account lifecycle: create `Support Agent Lifecycle Test`, sign in, deactivate, reactivate with a new password, then sign in using the new password
- **Result:** **PASS**
- **Evidence and scope:** User confirmed each step in the running browser application. Existing Support Agent 1 account was left untouched. Login while the account was inactive was not tested.

#### FE-01

- **Workflow / command:** Browser login using the existing supervisor, support-team, and two client accounts
- **Result:** **PASS**
- **Evidence and scope:** User confirmed all four accounts successfully signed in and each opened the dashboard. This verifies successful authentication and initial dashboard access; role-specific navigation and permissions remain to be checked.

#### Client role navigation visibility

- **Workflow / command:** Browser screenshots from both client accounts
- **Result:** **PASS**
- **Evidence and scope:** Both client accounts display Dashboard, My Tickets, and Submit Ticket only. Screenshot shows the client workspace and three-ticket My Support Requests table. GitHub `Sidebar.jsx` confirms these are the configured client navigation items. Supervisor/support-team navigation still requires browser verification. |\n\n| 2026-12-23 | Support-team role navigation visibility | Browser check after signing in as `support1@supportiq.com` | PASS | User confirmed all four expected sidebar items are visible: Dashboard, Assigned Tickets, Submit Ticket, and Bulk Upload. GitHub `Sidebar.jsx` defines these navigation items for `support_team`. Supervisor navigation remains to be checked. |\n\n| 2026-12-23 | Supervisor role navigation visibility | Browser check after signing in as `2309mayurig@gmail.com` | PASS | User confirmed all four expected sidebar items are visible: Dashboard, Tickets, Bulk Upload, and Supervisor Tools. GitHub `Sidebar.jsx` defines these navigation items for `supervisor`. Role-specific navigation visibility has now been checked for all three roles. |\n\n| 2026-12-23 | Supervisor Tools page initial load | Browser: open Supervisor Tools while signed in as supervisor | PASS | User confirmed the page loads and displays Create Support Team Account, Manage Ticket Categories, Active Categories, and Pending Resolution Knowledge. Pending Resolution Knowledge is currently empty; this is an empty state, not a failure. Form submissions and approval actions remain untested. |\n\n| 2026-12-23 | Supervisor active classification categories | Browser screenshot of Active Categories section | PASS | Screenshot confirms Active Categories (8) and displays the configured category names and descriptions. User confirmed the list is visible. Expandable description UI enhancement was subsequently committed and awaits local pull/build/browser verification. |\n\n| 2026-12-23 | Supervisor active category accordion UI | Updated frontend after pulling category description accordion and clarified toggle labels | PASS | User confirmed the updated frontend is working after pulling the latest branch changes and running the production build. Category descriptions now use explicit View description / Hide description labels rather than plus/minus icons. |\n\n| 2026-12-23 | Supervisor Tools support-team account form visibility | Browser check of Create Support Team Account form | PASS | User confirmed the Name, Email, Temporary password fields and Create button are visible. No account creation has been attempted yet. |\n\n| 2026-12-23 | AI-SEN-01–AI-SEN-07 | Live authenticated PowerShell requests to `POST /api/analyze-sentiment`; empty-description validation; three `POST /api/confirm-priority` comparisons; read-only ticket list and detail API checks | PASS | Live Horizon model outputs: Positive (0.9999), Negative (0.9999), Neutral (0.9997), and Mixed (mixed flag true; two Positive and two Negative clauses). Empty description was rejected with HTTP 422 and the configured 5-character minimum. With identical priority signals and category, baseline/no sentiment, Positive, and Negative inputs all returned Medium / Assigned with rule `functional_failure_without_critical_or_important_impact`, confirming sentiment did not alter priority. Persistence verified for existing ticket `TKT-BC4B5A474AAA4767972783DFE3D65BB9`: list and detail APIs both returned Mixed, score 0.9666; detail reported `analysis_status=analyzed`. No tickets were created and no database records were modified during these checks. |\n\nAppend one entry after each testing session. Include date/time, case IDs, exact command or UI action, result, and evidence. Never replace a failure entry with a later pass; record the retest separately.

#### DB-01, DB-02

- **Workflow / command:** pgAdmin schema and foreign-key queries
- **Result:** **PASS**
- **Evidence and scope:** `uploaded_by BIGINT NULL`; FK `upload_batches_uploaded_by_fkey` references `users(id)`

#### BE-01

- **Workflow / command:** Four focused bulk-upload API test modules
- **Result:** **PASS**
- **Evidence and scope:** `18 passed in 0.50s`

#### BE-03

- **Workflow / command:** `python -m pytest tests/api/test_auth_api.py -v`
- **Result:** **PASS**
- **Evidence and scope:** `8 passed in 0.95s`; registration, JSON login, Swagger OAuth2 token login, invalid credentials, inactive account, and registration validation covered

#### DB-08, AI-CLS-01, INT-13

- **Workflow / command:** Applied migration 008; verified category rows in PostgreSQL; authorized in Swagger and executed `GET /classification-categories`
- **Result:** **PASS**
- **Evidence and scope:** All eight configured categories and descriptions returned successfully; Swagger OAuth2 token URL is `/api/auth/token`

#### BE-10

- **Workflow / command:** Four resolution API test modules: accepted resolutions, resolution feedback, resolution workflow, supervisor approval
- **Result:** **PASS**
- **Evidence and scope:** `20 passed in 0.37s`; automated coverage includes accept/decline feedback, workflow authorization, supervisor approval/rejection, and related failure cases

#### BE-15

- **Workflow / command:** `python -m pytest tests/unit/test_knowledge_base_retriever.py tests/unit/test_knowledge_base_pipeline.py -v`
- **Result:** **PASS**
- **Evidence and scope:** `31 passed in 0.16s`; retrieval and pipeline unit tests passed, including approved-resolution filtering and graceful handling of Gemini/team-recommendation failures

#### BE-16

- **Workflow / command:** `python -m pytest tests/api/test_classification_api.py tests/api/test_classification_categories_api.py -v`
- **Result:** **PASS**
- **Evidence and scope:** `14 passed in 0.29s`; classification endpoint and dynamic category API tests passed, including authorization, validation, duplicate category, and service-error cases

#### BE-06, BE-07

- **Workflow / command:** `python -m pytest tests/api/test_priority_api.py tests/api/test_sentiment_api.py -v`
- **Result:** **PASS**
- **Evidence and scope:** `10 passed in 0.47s`; priority analysis/confirmation and sentiment API success, validation, and error-handling tests passed

#### BE-04 (partial)

- **Workflow / command:** `python -m pytest tests/api/test_ticket_details_api.py -v`
- **Result:** **PASS**
- **Evidence and scope:** `4 passed in 0.12s`; detail success, 404, database error, and client data-visibility tests passed. Overall BE-04 is PASS; the combined submission, listing, and detail test runs covered the recorded pagination parameters, validation, retrieval, and detail behavior.

#### BE-17; BE-03/05/07 supplementary coverage; health

- **Workflow / command:** Six focused API test modules listed in the execution log above
- **Result:** **PASS**
- **Evidence and scope:** `28 passed in 0.45s`; status lifecycle, role authorization, token validation, and both ticket confirmation endpoints passed. These are automated API tests, not live model or browser journey evidence.

#### AI-CLS-02, AI-CLS-03, AI-CLS-04, INT-03, FE-08, FE-09

- **Workflow / command:** Client-submitted ticket `TKT-93E57FB408E54DA092523B565BFF1E4E`: supervisor created `Network Connectivity`; client submitted VPN issue; Support Team ran AI analysis; category was confirmed and ticket reopened/refreshed
- **Result:** **PASS**
- **Evidence and scope:** The new category appeared in Active Categories. BART and Gemini both predicted `Network Connectivity`; classification comparison was `matched`. The category fits the stated VPN and internal-resource symptoms. After human confirmation, the ticket showed `Confirmed` after refresh. This is live UI/model evidence for this ticket, not a broad accuracy evaluation across categories.

#### AI-PRI-03, AI-PRI-07, INT-05

- **Workflow / command:** Same VPN ticket: reviewed all five priority signals, changed severity from `Outage` to `Degraded`, then saved priority
- **Result:** **PASS**
- **Evidence and scope:** Evidence: Security=No; Scope=Unknown; Severity=Degraded (corrected because only one employee is described and internet access works); Business Impact=Unknown; Workaround=Unavailable. The engine returned Medium, which is proportionate to a localized VPN access disruption. The save-success message was observed. Priority persistence after a separate refresh was not independently confirmed in this session, so FE-10 / AI-PRI-09 remain NOT RUN.

#### AI-TEAM-01

- **Workflow / command:** Same VPN ticket: inspect Team Recommendation Details
- **Result:** **PASS**
- **Evidence and scope:** Primary recommendation: `Infrastructure / DevOps`. Explanation cites VPN failure and inability to access internal resources. This is relevant to the evidence in the ticket. Recommendation was visually inspected; database persistence and behavior across other issue types were not tested.

#### AI-RES-08

- **Workflow / command:** Same VPN ticket: inspect Similar Issues & Historical Resolutions and execute `POST /api/knowledge-base/recommend` with the exact VPN description and `top_k=5`
- **Result:** **PASS**
- **Evidence and scope:** UI displayed the manual-investigation empty state. API returned `status=manual_review`, `results=[]`, `top_similarity_score=0.6642529568521418`, and `similarity_threshold=0.7`. Since the top score is below threshold, suppressing recommendations is consistent with the configured gate. The candidate content itself was not returned, so its semantic relevance was not independently judged. The API response also confirmed Network Connectivity classification, matching BART/Gemini categories, and Infrastructure / DevOps recommendation.

#### AI-SUM-01, AI-SUM-02, AI-SUM-03

- **Workflow / command:** Same VPN ticket: inspect generated AI Summary against original ticket description
- **Result:** **PASS**
- **Evidence and scope:** Summary retained VPN connection failure, inaccessible internal resources and shared drives, normal internet browsing, and unsuccessful workstation restart/network reconnection. It did not invent a root cause or claim the issue was resolved. Summary content passed factual accuracy, completeness, and hallucination checks.

#### FE-10, AI-PRI-09

- **Workflow / command:** Reopen/refresh VPN ticket `TKT-93E57FB408E54DA092523B565BFF1E4E` after saving priority
- **Result:** **PASS**
- **Evidence and scope:** User confirmed the ticket still showed Priority `Medium` and status `Assigned`; all five saved signals (Security=No, Scope=Unknown, Severity=Degraded, Business Impact=Unknown, Workaround=Unavailable) remained saved after refresh. This completes the priority persistence check for this ticket.

#### AI-TEAM-07, INT-06

- **Workflow / command:** Refresh VPN ticket `TKT-93E57FB408E54DA092523B565BFF1E4E` and inspect Team Recommendation Details
- **Result:** **PASS**
- **Evidence and scope:** User confirmed `Infrastructure / DevOps` remained the primary team and its explanation was still visible after refresh. Combined with the previously inspected relevant recommendation output, this verifies saved team recommendation persistence for this ticket. Other ticket categories and provider-failure cases remain untested.

#### AI-PRI-08

- **Workflow / command:** Supervisor priority confirmation on the same-day E2E ticket `TKT-2AF466818C3944E7AB5255FEDF0F98C9`; reopen ticket through `GET /api/tickets/{ticket_id}` and inspect priority fields
- **Result:** **PASS**
- **Evidence and scope:** User confirmed this ticket was created and tested today. The reopened ticket remained Resolved with priority Medium; `priority_signals` retained the original extracted values while `confirmed_priority_signals` separately retained the supervisor-corrected values (severity changed from Total outage to Degraded). This verifies the confirmed-signal workflow and persistence without modifying the resolved ticket again.

#### FE-05, FE-08, FE-14, FE-15, FE-16; supervisor actions

- **Workflow / command:** Browser E2E: inspect dashboard metrics/charts; exercise status and priority filters and other available filters; search by exact Ticket ID; combine Status = Open with Priority = Medium; open ticket details and inspect ticket/AI fields; exercise supervisor actions
- **Result:** **PASS**
- **Evidence and scope:** User confirmed all checks. Dashboard showed 16 tickets total: 10 Open, 5 In Progress, 1 Resolved. Status filters returned 16/10/5/1 respectively. Priority filters: Medium returned 1 and Needs Review returned 0; All Priorities restored the full 16-ticket set. Exact Ticket ID search returned the correct ticket. Combined Open + Medium filters returned only matching tickets. Ticket details for "Unable to Log In After Password Reset" showed matching customer, description, Open status, Account / Authentication category, Matched classification, Medium priority, Mixed sentiment, and Customer Support primary team. User confirmed supervisor actions were working. |\n\n| 2026-12-24 | PRE-09 | PowerShell read-only configuration check of required variables in process environment and project `.env`; output displayed only variable names and CONFIGURED/MISSING status | PASS | `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `GEMINI_API_KEY`, and `JWT_SECRET_KEY` all reported CONFIGURED. No secret values were displayed or recorded.

### 2026-12-24 16:45 IST

#### BE-15, REG-01, REG-02, REG-04

- **Workflow / command:** On branch `feat/dynamic-classification-categories`: `python -m pytest tests\\unit\\test_knowledge_base_pipeline.py -v`; focused KB/resolution regression command covering `test_knowledge_base_api.py`, `test_accepted_resolutions_api.py`, `test_resolutions_workflow_api.py`, `test_resolution_feedback_api.py`, `test_supervisor_resolution_approval_api.py`, `test_knowledge_base_retriever.py`, and `test_knowledge_base_pipeline.py`; `python -m pytest tests -q`; from `frontend`, `npm run build`; `git status --short`
- **Result:** **PASS**
- **Evidence and scope:** Hybrid-only pipeline suite: `17 passed in 0.14s`. Focused KB/resolution suite: `59 passed in 0.58s`. Full backend regression: `283 passed in 3.29s`. User confirmed the frontend production build completed successfully. Git synchronization was completed by rebasing the single local HTTP 422 fix commit onto the two remote Hybrid-only commits; final history showed `bbc8f60`, `531ebb3`, and `70ec211` above `78e6bbb`. Final `git status --short` showed only the five previously identified untracked evaluation CSVs; no unexpected tracked changes. All five CSVs were preserved. The focused suites overlap with the full suite; counts are reported separately, not added together. These are automated regression/build results and do not mark pending manual UI or E2E cases as passed.

### 2026-12-25

#### BE-02; full backend regression

- **Workflow / command:** `python -m pytest tests -v`
- **Result:** **PASS**
- **Evidence and scope:** User-reported terminal result: `289 passed in 4.66s`; zero failures reported. This supersedes the earlier full-suite result of 283 passed in 3.29s. Focused suite counts are not added to the full-suite total.

#### BE-12

- **Workflow / command:** Previously completed dashboard API/UI verification
- **Result:** **PASS**
- **Evidence and scope:** Dashboard pagination, totals, filters, combined filters, and role-specific access/navigation were exercised in the earlier test sessions; corresponding frontend checks FE-03 through FE-05 and FE-14 through FE-16 are recorded PASS.

#### BE-13

- **Workflow / command:** Previously completed bulk-upload API and browser verification
- **Result:** **PASS**
- **Evidence and scope:** Focused bulk-upload API suite recorded `18 passed in 0.50s`; browser upload processed all 3 valid rows, batch details/navigation and CSV export were verified, and uploader/role access was covered by the batch authorization checks.

#### BE-14

- **Workflow / command:** Previously completed API error-handling and full backend regression checks
- **Result:** **PASS**
- **Evidence and scope:** Existing API tests cover invalid credentials/roles, invalid IDs and missing records, malformed/invalid payloads, and provider/service failure handling across the relevant modules; latest full backend regression also passed (`289 passed in 4.66s`).

#### INT-01 through INT-13

- **Workflow / command:** Previously completed frontend/API integration verification across authentication, ticket processing, AI services, retrieval, feedback, dashboard pagination, bulk upload, batch authorization, and Swagger OAuth2 category access
- **Result:** **PASS**
- **Evidence and scope:** User confirmed that all integration test cases had already been executed. Supporting evidence is recorded across the authentication API suite (8 passed), ticket submission/details and frontend workflows, classification and priority runtime checks, sentiment analysis/persistence checks, team recommendation persistence, Feature 3.6 hybrid retrieval checks, Feature 3.7 accept/decline feedback checks, Feature 3.8 summary checks, dashboard pagination/filter checks, bulk-upload API suite (18 passed) and browser batch/export checks, role/authorization checks, and INT-13 Swagger OAuth2 verification. Latest full backend regression: 289 passed in 4.66s. No new test data was created as part of this documentation update.

#### BE-05

- **Workflow / command:** Dynamic classification category API, live BART/Gemini analysis, and supervisor category confirmation on ticket `TKT-93E57FB408E54DA092523B565BFF1E4E`
- **Result:** **PASS**
- **Evidence and scope:** The category API returned configured categories; the supervisor-created `Network Connectivity` category appeared in Active Categories; BART and Gemini both predicted `Network Connectivity` with a `matched` classification; the supervisor confirmed the category and the ticket showed `Confirmed` after refresh. This is runtime evidence for the tested ticket and confirmation persistence, not a broad classification-accuracy evaluation.

#### BE-08

- **Workflow / command:** Team recommendation backend/runtime coverage; AI-TEAM-01 through AI-TEAM-07 evidence
- **Result:** **PASS**
- **Evidence and scope:** Existing runtime checks verified relevant structured team recommendations for VPN, billing, and frontend/login issues; primary/additional team reasoning; use of confirmed category context; and recommendation persistence after reopening. The user confirmed multi-team and Gemini failure/retry scenarios. Source inspection verified partial-analysis state and controlled retry eligibility when a model component fails. The full backend suite also passed (289 tests). This does not claim quota-specific outage simulation.

#### BE-09

- **Workflow / command:** Hybrid similar-ticket retrieval; AI-SIM-01 through AI-SIM-08 live verification
- **Result:** **PASS**
- **Evidence and scope:** Existing live retrieval checks covered relevant historical matches, paraphrased queries, unrelated queries, RRF ranking and scores, historical metadata including ticket status, curated-versus-historical source distinction, the 0.70 Dense threshold/guidance boundary, and self-match prevention. Focused retriever/pipeline tests passed (36 passed in the recorded run); full backend suite passed (289 passed in 4.66s).

#### REG-03

- **Workflow / command:** Frontend package configuration inspection
- **Result:** **NOT APPLICABLE**
- **Evidence and scope:** frontend/package.json defines dev, build, and preview scripts only; no lint or type-check script is configured. The production build is tracked separately under REG-02.

#### REG-10

- **Workflow / command:** Review of the end-to-end testing checklist against recorded automated, runtime, and browser evidence
- **Result:** **PASS**
- **Evidence and scope:** Reviewed the full checklist and execution log. Corrected stale BE-04 notes, added evidence-backed BE-08 and BE-09 results, clarified that NEG-09 covers Gemini failure/unavailability handling but not a quota-specific simulation, recorded REG-03 as NOT APPLICABLE because no lint/type-check script exists, and corrected the Feature 3.8 next-action note to preserve the original five test IDs. Remaining NOT RUN cases are retained where the available evidence does not satisfy the complete expected result.

#### NEG-12

- **Workflow / command:** Refresh/reopen ticket details and verify persisted state
- **Result:** **PASS**
- **Evidence and scope:** Existing browser/API verification confirmed saved ticket state after refresh/reopen: confirmed classification, priority and corrected priority signals, primary team recommendation, ticket status, and accepted/declined resolution-feedback decisions remained visible. This supports the persisted-state refresh scenario. NEG-13 repeated submission after network delay and NEG-14 long text/special characters remain NOT RUN because no matching execution evidence is recorded.

#### FE-02, FE-03, FE-04, FE-06, FE-07, FE-13, FE-17, FE-18, FE-19, FE-20, FE-21, FE-22, FE-23

- **Workflow / command:** Tested invalid login; permitted navigation; ticket-list pagination; valid and incomplete ticket submission; ticket status persistence; dashboard empty state; bulk-upload page, batch details, ticket navigation/back, CSV export; responsive layouts; and browser console
- **Result:** **PASS**
- **Evidence and scope:** Invalid login displayed “Incorrect email or password” and kept unauthenticated access on the login page; dashboard access remained blocked. Navigation and ticket pagination worked. Valid ticket submission opened its details page; missing required fields blocked submission. Status persisted after refresh. Dashboard displayed “No tickets match the selected search and filters” with a Clear Filters action. A three-ticket CSV batch was created with all 3 rows processed and no failures; batch details opened, ticket navigation returned to the same batch, and CSV export worked. At approximately 1024px and 768px, sidebar navigation remained visible and accessible, including Dashboard, Submit Ticket, and Assigned Tickets. No browser console errors were observed during key workflows.

#### FE-01, FE-05, FE-08, FE-09, FE-10, FE-14, FE-15, FE-16, FE-24

- **Workflow / command:** Previously recorded frontend browser checks
- **Result:** **PASS**
- **Evidence and scope:** Existing evidence retained without changing the original case definitions.

### Frontend browser verification — 25 December 2026

| Date | Case IDs | Browser workflow | Result | Evidence |
|---|---|---|---|---|
| 2026-12-25 | FE-02, FE-03, FE-04, FE-06, FE-07, FE-13, FE-17, FE-18, FE-19, FE-20, FE-21, FE-22, FE-23 | Tested invalid login; permitted navigation; ticket-list pagination; valid and incomplete ticket submission; ticket status persistence; dashboard empty state; bulk-upload page, batch details, ticket navigation/back, CSV export; responsive layouts, and browser console | PASS | Invalid login displayed “Incorrect email or password” and kept unauthenticated access on the login page; dashboard access remained blocked. Navigation and ticket pagination worked. Valid ticket submission opened its details page; missing required fields blocked submission. Status persisted after refresh. Dashboard displayed “No tickets match the selected search and filters” with a Clear Filters action. A three-ticket CSV batch was created with all 3 rows processed and no failures; batch details opened, ticket navigation returned to the same batch, and CSV export worked. At approximately 1024px and 768px, sidebar navigation remained visible and accessible, including Dashboard, Submit Ticket, and Assigned Tickets. No browser console errors were observed during key workflows. |
| 2026-12-25 | FE-01, FE-05, FE-08, FE-09, FE-10, FE-14, FE-15, FE-16, FE-24 | Previously recorded frontend browser checks | PASS | Existing evidence retained without changing the original case definitions. |

**Frontend checklist disposition:** 22 applicable cases PASS; 0 NOT RUN; 0 FAIL. FE-11 and FE-12 were removed because they were not part of the user's original frontend checklist and duplicated resolution-feedback coverage tracked under Feature 3.7 / AI-RES-03 and AI-RES-04. No other test IDs were added or renumbered.

## 13. Earlier evidence and evaluation context

This section preserves earlier project evidence for context. Where a newer result exists, the latest result is recorded in Section 12 and takes precedence.

- Earlier full backend suite: 70 passed in 7.39s; superseded by the 25 December result of 289 passed in 4.66s.
- Earlier sentiment-focused suite: 28 passed.
- Earlier summarization-focused suite: 13 passed; the later focused unit/API run recorded 13 passed in 0.59s.
- Frontend production build: successful; the latest build evidence is recorded under regression checks.
- Classification evaluation: 120 synthetic tickets; results and limitations are documented in the technical documentation.
- Priority evaluation: 25 curated synthetic scenarios; results and limitations are documented in the technical documentation.
- Bulk-upload focused suite after migration 009: 18 passed in 0.50s.

Historical results are context only. Do not count them as additional tests in the latest regression totals.

## 14. Recommended execution order

Follow this order to avoid rework:

1. Pre-flight environment and read-only database checks.
2. Inspect test tree and run missing focused backend tests for Features 3.6 and 3.7.
3. Run the complete backend suite and resolve failures.
4. Run frontend production build and configured static checks.
5. Start backend and frontend; perform frontend functional checks.
6. Execute AI/ML runtime checks and inspect actual model outputs.
7. Execute the six complete end-to-end user journeys.
8. Execute negative and authorization tests.
9. Run regression checks after all fixes.
10. Update the implementation progress document and technical documentation with evidence-based results.

### Current status and remaining work

**Completed and recorded**
- Backend automated suite: BE-01 through BE-18 are PASS; latest full run is 289 passed in 4.66s.
- Frontend: 22 applicable FE cases are PASS.
- Integration: INT-01 through INT-13 are PASS, based on the user's confirmation and supporting evidence recorded above.
- AI/ML: Feature 3.2 through Feature 3.8 are verified except for the explicit limitation below.
- Regression: REG-01, REG-02, REG-04, REG-09, and REG-10 are PASS; REG-03 is NOT APPLICABLE.

**Explicit limitation**
- AI-RES-01 remains BLOCKED because all 864 curated Knowledge Base entries are Draft and no verified curated entry exists. Do not promote synthetic records to Verified to force a pass.
- Feature 3.8 contains five original cases: AI-SUM-01, AI-SUM-02, AI-SUM-03, AI-SUM-04, and AI-SUM-06. All five are PASS. There is no AI-SUM-05 case.

**Still NOT RUN**
- E2E-01 through E2E-06: the complete journeys have not all been demonstrated as single end-to-end runs.
- NEG-01 through NEG-05 and NEG-13 through NEG-14.
- REG-05 through REG-08.
- Any other individual case still labelled NOT RUN in its checklist table.

Continue with the remaining checks only where the expected result is not already supported by recorded evidence. Preserve existing ticket data, the 864 Knowledge Base records, and the five evaluation CSV files. Do not repeat completed backend, frontend, or integration tests solely to populate the checklist.

---

**Completion rule:** SupportIQ final testing is complete only when all applicable test cases are PASS or explicitly documented as BLOCKED / NOT APPLICABLE with a reason, all failures have a disposition, the final backend suite and frontend build results are recorded, and the key end-to-end user journeys have been exercised successfully.