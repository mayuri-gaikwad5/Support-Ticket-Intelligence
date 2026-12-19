# SupportIQ — Testing and Evaluation Report

## 1. Purpose and scope

This report separates three kinds of evidence:

1. **Repository test assets:** automated test files present in the repository.
2. **Recorded model experiments:** results documented in existing evaluation reports.
3. **Unverified runtime behavior:** functionality visible in source code but not demonstrated by a test run recorded in this report.

No test execution was performed as part of preparing this documentation. Therefore, this report does not claim that the current repository passes its test suite.

## 2. Testing approach

The project should be tested at multiple levels:

| Test level | What it should verify | Relevant areas |
|---|---|---|
| Unit | Pure transformations, validation, category combination, priority rules, request schemas | Classification combination, priority engine, schemas |
| Integration | Route-to-service orchestration, database persistence, KB retrieval, confirmation and feedback writes | FastAPI routes, ticket service, PostgreSQL/pgvector |
| AI evaluation | Model outputs against a fixed labelled or graded dataset | Classification, sentiment, retrieval, priority, team routing, summary |
| End-to-end | User-facing ticket submission, analysis display, human confirmation, accepted resolution, ticket status, CSV upload | React UI + FastAPI + database |
| Operational | External API failure, retry behavior, partial analysis, latency, pagination, CSV limits | Gemini integration, API routes, dashboard/list views |

## 3. Automated test assets found in the repository

The following paths were present in the inspected repository tree:

| Path | Repository state observed |
|---|---|
| `tests/unit/test_data_cleaning.py` | Empty file (0 bytes) |
| `tests/unit/test_embeddings.py` | Empty file (0 bytes) |
| `tests/integration/__init__.py` | Empty package initializer |
| `tests/evaluation/__init__.py` | Empty package initializer |
| `ai_engine/classification/test_gemini_classifier.py` | Test-like module present; not executed for this report |
| `ai_engine/classification/test_zero_shot.py` | Test-like module present; not executed for this report |
| `ai_engine/sentiment/evaluation/test_sentiment_samples.py` | Evaluation script present; not executed for this report |
| `ai_engine/sentiment/evaluation/test_real_ticket_samples.py` | Evaluation script present; not executed for this report |

**Status:** Automated test coverage is not established by the presence of these files. The two test files under `tests/unit/` are empty, and the package initializer files contain no tests. Test-like scripts elsewhere in the AI engine require inspection and controlled execution before they can be counted as passing automated tests.

## 4. Existing model evaluation evidence

### 4.1 Sentiment model comparison

Source: `docs/sentiment_analysis/sentiment_model_evaluation.md`.

The report records a comparison on 30 synthetic samples:

| Model | Correct samples | Accuracy on the reported sample |
|---|---:|---:|
| CardiffNLP baseline | 24 / 30 | 80.00% |
| Horizon Labs sentiment model | 29 / 30 | 96.67% |

The same report records 432/507 (85.21%) agreement on another ticket sample. The latter tickets did not have human-verified sentiment labels, so this is model agreement, not accuracy. These small-sample figures are preliminary and should not be generalized to production traffic.

### 4.2 Historical retrieval experiment

Source: `docs/dataset_analysis/retrieval_model_evaluation.md`.

The existing experiment reports seven queries and 35 candidate pairs with manually assigned relevance grades. It compares an embedding retriever with an experimental Cross-Encoder reranker:

| Metric | Embedding retriever | Experimental reranker |
|---|---:|---:|
| Mean nDCG@5 | 0.7971 | 0.8359 |
| Top-1 fully relevant rate | 0.2857 | 0.4286 |
| Mean Precision@5 | 0.2857 | 0.2857 |

This is a historical-ticket retrieval experiment. It is not a benchmark of the active Knowledge Base retrieval pipeline, which uses MiniLM embeddings and pgvector. The current pipeline does not invoke the experimental Cross-Encoder reranker.

## 5. Evaluation coverage and gaps

| Component | Evidence currently documented | Additional validation required |
|---|---|---|
| BART/Gemini classification | Source implementation and status-handling logic | Labelled in-scope/out-of-scope and category test set; per-class precision, recall, macro-F1, confusion matrix |
| Knowledge-base retrieval | Runtime threshold and separate historical retrieval experiment | Representative KB queries with graded relevance; Precision@K, Recall@K, MRR, nDCG@K |
| Priority | Signal schema and deterministic rule implementation | Human-verified priority labels; per-class metrics and review-state analysis |
| Sentiment | Small synthetic comparison and model agreement sample | Larger representative human-labelled set; macro-F1 and per-class metrics |
| Team recommendation | Prompt and response-validation implementation | Human-approved routing labels; top-1/top-3 accuracy and acceptance rate |
| Summarization | Prompt-driven generation implementation | Human review for factuality, completeness, relevance, and unsupported claims |
| API and persistence | Route/service implementation | Automated route tests, DB integration tests, error-path tests |
| Bulk upload | Validation, duplicate handling, row outcomes in route code | CSV fixture tests for malformed files, limits, duplicates, partial failure, and export |
| Dashboard | React dashboard implementation | Verify full-dataset pagination and metric correctness against database totals |
| Performance | No measured benchmark cited | Record p50/p95 latency, external API failure rate, throughput, and resource use |

## 6. Recommended test cases

### 6.1 Ticket submission and persistence

- Valid ticket creates one unique ticket record and returns HTTP 201.
- Missing or invalid title, description, customer name, or email returns validation failure.
- Each analysis stage failing independently produces a warning and does not incorrectly claim complete analysis.
- Database insertion failure returns an error and does not claim the ticket was saved.
- Ticket list pagination returns the requested page and a total count matching the filter.
- Ticket detail returns 404 for an unknown ticket identifier.

### 6.2 Classification and human review

- Both models identify out-of-scope input: pipeline returns out-of-scope and does not retrieve KB candidates.
- BART/Gemini scope disagreement: review state is returned.
- Gemini unavailable: result is marked validation unavailable.
- Matching primary categories: matched state is returned.
- Different primary categories or Gemini review status: human review is required.
- Invalid or duplicate confirmed categories are rejected.
- Human confirmation is persisted and team recommendation is regenerated from confirmed categories.

### 6.3 Knowledge-base retrieval and resolution acceptance

- Empty query and invalid `top_k` are rejected.
- Retrieval returns no more than the requested number of canonical issues.
- Only the highest-ranked query variation per canonical issue is returned.
- Score below 0.70 produces manual review.
- Score at or above 0.70 is still labelled as a candidate requiring human verification.
- Accepted resolution is saved once; duplicate acceptance does not append the same object again.

### 6.4 Priority and sentiment

- Priority engine handles each supported signal value and unknown/missing evidence.
- Sentiment is not passed to or used by the priority engine.
- Human-confirmed signals trigger recalculation.
- Sentiment wrapper handles empty text validation and truncation at the configured maximum length.
- Gemini service errors are surfaced using the route's documented error behavior.

### 6.5 CSV batch processing

- Reject non-CSV files, missing headers, missing required columns, invalid UTF-8, empty CSV, files larger than 5 MB, and uploads over 100 rows.
- Process valid rows through the same ticket service as manual submissions.
- Skip duplicates within the uploaded file and duplicates already in storage.
- Preserve row numbers and return success/failure/skipped outcomes.
- Set batch status to completed, partial, or failed consistently with row outcomes.
- Batch detail and CSV export match the stored batch records.

## 7. Test execution record

| Item | Result |
|---|---|
| Test suite executed while preparing this report | No |
| Automated pass/fail count | Not measured |
| Unit-test coverage | Not measured; two files under `tests/unit/` are empty |
| Integration-test coverage | Not measured |
| End-to-end test coverage | Not measured |
| Performance / load testing | Not measured |

Run tests in a configured environment before reporting pass/fail results. Example command from the repository root:

```powershell
pytest -q
```

The command alone does not establish a passing result. Record the execution date, environment, exact command, pass/fail/skip counts, and any external services or database fixtures required.

## 8. Quality and evaluation recommendations

1. Add isolated unit tests for pure classification-combination and priority-rule functions.
2. Add API tests with FastAPI's test client and mocked external Gemini/model dependencies.
3. Add PostgreSQL integration tests against a disposable test database with pgvector enabled.
4. Keep AI evaluation datasets separate from training or prompt-tuning samples; document label provenance and split strategy.
5. Add regression fixtures for ambiguous, multi-issue, out-of-scope, and low-evidence tickets.
6. Validate dashboard aggregates against complete paginated data, not only the first page of the ticket endpoint.
7. Publish only metrics that can be reproduced from a documented dataset, model identifier, evaluation script, and run record.

## 9. Conclusion

The repository contains implemented AI workflows and two existing model-evaluation reports, but the automated test coverage and current end-to-end reliability are not established by this documentation review. The sentiment and historical retrieval measurements are preliminary and have explicit scope limitations. A reproducible test run and expanded labelled evaluation are required before claiming complete test coverage or production-level model performance.
