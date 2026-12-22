# Support Ticket Intelligence (SupportIQ)
## Project Technical Documentation

> **Documentation scope:** This document describes the implementation inspected in the repository. It distinguishes current implementation from historical experiments and preliminary evaluation results. Model scores are not presented as calibrated probabilities, and no unmeasured performance claims are made.

## 1. Project overview

SupportIQ is an AI-assisted support-ticket analysis and management application. It combines transformer-based zero-shot classification, Gemini-based structured analysis and generation, sentence-embedding retrieval over a curated knowledge base, deterministic priority rules, and human confirmation workflows.

The system is intended to help support teams understand incoming tickets, identify relevant categories, assess impact, find potentially relevant knowledge-base issues, recommend responsible teams, and maintain a searchable record of submitted tickets. AI outputs are decision-support suggestions; classification disagreements and uncertain analysis should be reviewed by a human.

## 2. System architecture

### 2.1 High-level architecture

```mermaid
flowchart TB
    U[Support agent / user] --> FE[React + Vite frontend]
    FE --> API[FastAPI application]
    API --> SVC[Ticket service]
    SVC --> CLS[Classification pipeline]
    SVC --> PRI[Priority analysis]
    SVC --> SEN[Sentiment analysis]
    SVC --> SUM[Ticket summarization]
    CLS --> BART[BART zero-shot classifier]
    CLS --> GEM[Gemini classification]
    CLS --> KB[Knowledge Base retrieval]
    CLS --> TEAM[Gemini team recommender]
    KB --> EMB[MiniLM sentence embeddings]
    KB --> PG[(PostgreSQL + pgvector)]
    PRI --> GEX[Gemini impact-signal extraction]
    GEX --> RULES[Deterministic priority engine]
    TEAM --> GEM
    SUM --> GEM
    SEN --> SM[Horizon Labs sentiment model]
    SVC --> STORE[(submitted_tickets)]
    API --> CONF[(classification_confirmations)]
    API --> FE
```

The diagram is a logical view of the main processing components. It does not imply that every component is a separate deployable service: the AI engine and FastAPI backend run as application modules.

### 2.2 Main repository areas

| Area | Responsibility |
|---|---|
| `frontend/` | React user interface, Vite development/build tooling, API integration |
| `backend/app/api/` | FastAPI routers and HTTP endpoints |
| `backend/app/services/` | Orchestration of ticket analysis and persistence |
| `backend/app/schemas/` | Pydantic request/response validation models |
| `ai_engine/classification/` | BART and Gemini ticket classification |
| `ai_engine/knowledge_base/` | Embedding generation, retrieval, and KB analysis pipeline |
| `ai_engine/priority/` | Gemini signal extraction and deterministic priority rules |
| `ai_engine/sentiment/` | Sentiment-analysis adapter |
| `ai_engine/summarization/` | Gemini ticket summarization |
| `ai_engine/team_recommendation/` | Gemini support-team recommendations |
| `ai_engine/database/` | PostgreSQL connection utilities |
| `data/knowledge_base/` | Curated knowledge-base source data and generated embeddings |
| `docs/` | API, architecture, dataset, and evaluation documentation |

### 2.3 Technology stack

| Layer | Technology | Role |
|---|---|---|
| Frontend | React 19 | Component-based user interface |
| Frontend tooling | Vite 7 | Local development server and production build |
| Charts | Recharts 3 | Data visualization components |
| Backend | Python, FastAPI | REST API and application orchestration |
| API validation | Pydantic | Request validation and typed schemas |
| ASGI server | Uvicorn | Serves the FastAPI application |
| NLP inference | Hugging Face Transformers | BART zero-shot classification |
| Sentence embeddings | Sentence Transformers | Semantic vector generation |
| ML runtime | PyTorch | Runtime dependency for transformer models |
| Generative AI | Google Gen AI SDK / Gemini | Classification, signal extraction, summaries, and team recommendations |
| Data processing | pandas, NumPy | Knowledge-base data and embedding preparation |
| Database | PostgreSQL | Persistent application and knowledge-base data |
| Vector search | pgvector | Similarity search over embeddings |
| Database access | psycopg | PostgreSQL connectivity |
| Configuration | python-dotenv / environment variables | Runtime configuration and API credentials |
| Testing | pytest (dependency declared) | Python test framework |

The root `requirements.txt` is a dependency list and contains placeholder comments; it is not a fully pinned reproducible lockfile. The frontend manifest declares React, React DOM, Recharts, and Vite. Runtime versions should be taken from the deployment environment rather than inferred from this document.

## 3. AI/ML models and methodology

### 3.1 Model inventory

| Capability | Model / service | Function |
|---|---|---|
| Initial scope and category classification | `facebook/bart-large-mnli` | Zero-shot classification against natural-language labels |
| Independent category validation | Gemini, configured by `GEMINI_MODEL_NAME` (code default: `gemini-3.5-flash-lite`) | Structured multi-category analysis and issue extraction |
| Knowledge-base embeddings | `sentence-transformers/all-MiniLM-L6-v2` | 384-dimensional normalized semantic embeddings |
| Priority signal extraction | Gemini, configured by `GEMINI_MODEL_NAME` | Extracts structured evidence signals; does not assign final priority |
| Priority assignment | Python deterministic rules | Maps validated signals and category to a priority or review state |
| Sentiment | `Horizon-Labs/multilingual-sentiment-small` (as named in existing evaluation documentation) | Positive / Negative / Neutral sentiment |
| Summarization | Gemini | Generates concise evidence-based ticket summaries |
| Team recommendation | Gemini | Selects from the application's defined support teams |

The Gemini model setting is read from `GEMINI_MODEL_NAME`; the code default is `gemini-3.5-flash-lite`. The model can therefore differ in a deployed environment if that variable is set.

## 4. Ticket classification

### 4.1 BART zero-shot classification

Implementation: `ai_engine/classification/category_classifier.py`.

The classifier loads `facebook/bart-large-mnli` through the Transformers `zero-shot-classification` pipeline. The loader is cached with `lru_cache(maxsize=1)`; the pipeline is configured with `device=-1` (CPU).

Classification has two stages:

1. **Scope detection:** BART compares the ticket with two natural-language descriptions: organizational support/IT work and requests unrelated to organizational support. If the second description ranks first, the classifier returns `out_of_scope` and skips category classification.
2. **Category prediction:** for in-scope text, BART compares the ticket against descriptive candidate labels for the eight categories below.

The eight categories are:

- Technical Issue
- Payment / Billing
- Account / Authentication
- Application Performance
- Data / Reporting Issue
- General Inquiry
- Feature Request
- Other

The candidate labels are category descriptions, not just category names. The top label becomes the predicted category; the code also returns scores for all candidate categories and scope descriptions.

These are zero-shot model scores. The implementation does not establish that they are calibrated probabilities.

### 4.2 Gemini classification

Implementation: `ai_engine/classification/gemini_classifier.py`; prompt definitions: `ai_engine/classification/prompt_library.py`.

Gemini receives the ticket and the category definitions. The prompt asks it to identify distinct issues, select one primary category and relevant secondary categories, explain the result, and return a structured JSON response. It distinguishes slow operations from failed operations, differentiates data/reporting issues from general technical failures, and instructs the model not to infer facts absent from the ticket. It can return `classified`, `out_of_scope`, or `review` status.

The classifier parses and validates the response against the supported category/status structure. Gemini is an independent classifier/validator; it is not the BART model.

### 4.3 Comparing model outputs and human review

Implementation: `ai_engine/knowledge_base/pipeline.py`, function `combine_classifications`.

- When both models identify a request as out of scope, the combined status is `out_of_scope`.
- If the models disagree about scope, the combined result is `disagreement` and review is required.
- If Gemini returns `review`, the result remains review-required.
- If both models are in scope and their primary categories match, the result is `matched`.
- If primary categories differ, the result is `disagreement`.
- If Gemini is unavailable, the result is `validation_unavailable`; the BART result is not represented as Gemini-validated.

The ticket-management API supports human confirmation of primary and secondary categories. The confirmation is saved in `classification_confirmations`, and the corresponding submitted ticket is updated with the confirmed categories and confirmation reference. A team recommendation is then generated using the confirmed categories.

### 4.4 Classification workflow diagram

```mermaid
flowchart TD
    A[Ticket description] --> B[BART scope detection]
    B -->|Out of scope| C[Out-of-scope result]
    B -->|In scope| D[BART category prediction]
    D --> E[Gemini structured classification]
    E --> F{Gemini response available?}
    F -->|No| G[Validation unavailable]
    F -->|Yes| H{Scope and primary category agree?}
    H -->|Yes| I[Matched classification]
    H -->|No / review| J[Human review required]
    G --> K[Persist analysis result]
    I --> K
    J --> L[Human confirms categories]
    L --> M[Save confirmation and update ticket]
    M --> N[Generate team recommendation from confirmed categories]
```

## 5. Knowledge Base retrieval and resolution assistance

### 5.1 Knowledge-base data

The curated source file is `data/knowledge_base/knowledge_base.csv`. The embedding generator expects fields including:

- `issue_id`, `issue_title`, `category`, and `application`
- `query_text` and `query_type`
- `symptoms` and `possible_causes`
- `diagnostic_steps` and `resolution_steps`
- `escalation_conditions` and `verification_status`

The source contains multiple query variations for canonical issues. The generator validates required columns, non-empty required values, and duplicate query text before creating embeddings.

### 5.2 Embedding generation

Implementation: `ai_engine/knowledge_base/embedding_generator.py`.

- Model: `sentence-transformers/all-MiniLM-L6-v2`.
- Embedding size: 384 dimensions.
- Encoding uses `normalize_embeddings=True`.
- The script validates the output shape, finite values, and approximately unit-length vectors.
- Embeddings and source metadata are written to a compressed NPZ artifact under `data/knowledge_base/embeddings/`.

The runtime retriever loads the same Sentence Transformer model and encodes each submitted query using normalized embeddings.

### 5.3 Vector retrieval

Implementation: `ai_engine/knowledge_base/retriever.py`.

The retriever:

1. Validates the query and `top_k` (integer from 1 through 10; default 5).
2. Encodes the query using MiniLM.
3. Queries the PostgreSQL `knowledge_base` table using pgvector cosine distance (`<=>`).
4. Calculates similarity as `1 - cosine_distance`.
5. Uses `ROW_NUMBER()` partitioned by canonical `issue_id` to retain only the closest query variation for each issue.
6. Orders canonical issues by similarity and returns up to `top_k` results, including diagnostic and resolution metadata.

The retriever supports an optional category filter, but the current pipeline calls it without a category filter.

### 5.4 Threshold and human verification

Implementation: `ai_engine/knowledge_base/pipeline.py`.

The current threshold constant is `SIMILARITY_THRESHOLD = 0.70`.

- A top score at or above the threshold produces `candidate_match`.
- A score below the threshold produces `manual_review`.
- No returned candidates produce `no_candidates`.

A candidate match is not proof that two tickets have the same root cause. The pipeline message explicitly requires human verification. The knowledge-base content should be checked for applicability before a resolution is accepted or applied.

The ticket-details UI displays the returned similar Knowledge Base records with their similarity score, issue metadata, symptoms, possible causes, and resolution guidance. Results below 0.70 can still be returned for review; the UI does not automatically hide them or disable the acceptance action based only on the score. Operators must therefore treat below-threshold and otherwise uncertain results as review candidates, not confirmed solutions.

### 5.5 Operator review and resolution acceptance

Implementation: `frontend/src/pages/TicketDetails.jsx` and `backend/app/api/routes/tickets.py`.

1. The operator inspects the suggested issue, similarity score, symptoms, possible causes, and resolution guidance.
2. The operator can select **Accept Resolution** for a result considered applicable.
3. The frontend sends the selected issue metadata and resolution steps to `POST /api/tickets/{ticket_id}/accepted-resolutions`.
4. The backend appends the resolution to the ticket's `accepted_resolutions` JSONB array, avoids inserting an identical resolution object twice, and returns the updated list.
5. The UI marks a saved issue as **Resolution Accepted** and lists saved resolutions in the ticket details.

**Current workflow limitation:** the inspected UI and API implement acceptance and duplicate prevention, but no explicit reject action, rejection reason, or rejected-resolution record was found. A result not accepted remains an unaccepted suggestion; the application does not persist an explicit rejection decision. Do not describe this as a complete accept/reject lifecycle.

### 5.6 Retrieval workflow diagram

```mermaid
flowchart TD
    A[Ticket description] --> B[MiniLM query embedding]
    B --> C[PostgreSQL / pgvector cosine search]
    C --> D[Rank query variations]
    D --> E[Keep best variation per issue_id]
    E --> F[Sort and return top-k issues]
    F --> G{Top similarity >= 0.70?}
    G -->|Yes| H[Candidate match]
    G -->|No| I[Manual review]
    H --> J[Human verifies issue and resolution]
    I --> J
    J --> K[Accept applicable resolution if appropriate]
```

## 6. Sentiment analysis

The sentiment adapter exposed to the application is `ai_engine/sentiment/sentiment_analyzer.py`, which imports `analyze_sentiment` from `ai_engine.sentiment.models.horizon_sentiment`. Existing sentiment evaluation documentation identifies the model as `Horizon-Labs/multilingual-sentiment-small` and describes three classes: Positive, Negative, and Neutral.

Sentiment describes the tone expressed in the ticket. It is not a measure of business impact, urgency, security risk, outage scope, or technical severity. The priority engine deliberately does not use sentiment as an input.

**Repository completeness limitation:** the referenced `ai_engine/sentiment/models/horizon_sentiment.py` module was not present in the GitHub repository tree inspected while preparing this document, although the adapter imports it. Therefore, the sentiment model's wrapper implementation and runtime preprocessing could not be independently verified from the committed source tree. The model name and evaluation results below are reported from the existing documentation, not as a fresh execution of the missing module. The repository should include that source module for a self-contained checkout.

## 7. Priority and impact analysis

### 7.1 Gemini signal extraction

Implementation: `ai_engine/priority/gemini_extractor.py`; prompt: `ai_engine/priority/prompt_library.py`.

Gemini extracts five structured signals from the ticket:

| Signal | Supported values |
|---|---|
| Security | Yes, Suspected, No, Unknown |
| Scope | Organization-wide, Multiple users, Individual, Unknown |
| Severity | Total outage, Degraded, Minor, Unknown |
| Business impact | Critical, Important, Non-critical, None, Unknown |
| Workaround | Available, Unavailable, Unknown |

The prompt directs the model to use Unknown when evidence is missing or unclear, avoid inferring security incidents or affected-user scope, and avoid using emotional tone as a priority signal. The extractor validates the structured response and supported values.

### 7.2 Deterministic priority engine

Implementation: `ai_engine/priority/priority_engine.py`.

Gemini extracts the evidence signals; the Python rule engine assigns the priority. This separation keeps final priority assignment in explicit application logic rather than asking the generative model to choose the priority directly.

The rule engine considers the validated signals and ticket category. It can return:

- Critical
- High
- Medium
- Low
- A review state with no assigned priority when evidence is insufficient or conflicting

The low-priority category set in the code includes General Inquiry and Feature Request. A workaround does not automatically reduce priority. The API also supports human confirmation of the signals and recalculates priority from the confirmed values. Sentiment is not passed into this engine.

### 7.3 Priority workflow diagram

```mermaid
flowchart TD
    A[Ticket description] --> B[Gemini extracts impact signals]
    B --> C{Signals valid?}
    C -->|No / unavailable| D[Priority analysis unavailable or review]
    C -->|Yes| E[Deterministic priority rules]
    E --> F{Evidence sufficient and consistent?}
    F -->|No| G[Human review; no forced priority]
    F -->|Yes| H[Critical / High / Medium / Low]
    G --> I[Human confirms or corrects signals]
    I --> J[Recalculate priority]
    H --> K[Persist priority and signals]
    J --> K
```

## 8. Team recommendations

Implementation: `ai_engine/team_recommendation/team_recommender.py`.

Gemini receives the ticket description, category context, identified issues, the allowed support teams, and their responsibility descriptions. The currently defined teams are:

- Backend Development
- Frontend Development
- Infrastructure / DevOps
- Database Team
- Finance / Billing Support
- Customer Support
- Product / Business Team

The prompt asks for one primary team when evidence is sufficient and additional teams only when they have a meaningful role in resolving a distinct or related issue. It instructs the model not to invent technical causes or assign teams based only on broad category associations. If evidence is insufficient, the expected result is a null primary team and an empty recommendations list.

The response is parsed and validated. Team names must belong to the allowed set; duplicates are rejected; each recommendation must include role, related issue, reason, and ticket evidence; and the primary-team declaration must agree with exactly one Primary recommendation.

The implementation allows up to two generation attempts. It retries once after three seconds for Gemini API status codes 429, 500, 502, 503, or 504. This is bounded retry handling, not a guarantee of service availability.

During initial analysis, a recommendation can be provisional. After a human confirms the categories, the ticket endpoint generates the recommendation again using those confirmed categories.

## 9. Ticket submission, analysis, and storage workflow

### 9.1 Orchestration

Implementation: `backend/app/services/ticket_service.py`, function `process_ticket`.

The ticket submission service creates a generated ticket identifier and runs the analysis stages independently:

1. Knowledge-base pipeline: BART/Gemini classification, KB retrieval, and provisional team recommendation.
2. Priority signal extraction and deterministic priority assignment.
3. Sentiment analysis.
4. Gemini summary generation.
5. Persistence of ticket fields and available analysis outputs.

Each analysis stage has its own exception handling. If an analysis stage fails, the service adds a warning and continues with the remaining stages. The overall analysis status is `partial` when warnings exist and `analyzed` otherwise. If the final database insert fails, the submission returns an HTTP error rather than claiming the ticket was saved.

### 9.2 Stored ticket information

The service inserts into `submitted_tickets`. The insert includes fields for:

- Generated ticket ID, title, description, customer name, and customer email
- Analysis status
- BART predicted category and category score
- Gemini primary and secondary categories
- Classification status
- Priority, extracted priority signals, and priority status
- Sentiment and sentiment score
- Generated summary
- Team recommendation
- Retrieved similar Knowledge Base results
- Submission source, upload batch ID, and source row number

The ticket API also reads and updates ticket status, classification confirmation, priority confirmation, and accepted resolutions. Accepted resolution entries are stored in the ticket's `accepted_resolutions` JSONB field; the endpoint avoids adding a duplicate JSON object already present in the array. The current workflow records acceptance only: it has no separate rejection endpoint or persisted rejection state.

### 9.3 Submission workflow diagram

```mermaid
flowchart TD
    A[Manual form or CSV batch] --> B[Validate submission]
    B --> C[Generate ticket ID]
    C --> D[Run KB and classification pipeline]
    D --> E[Extract priority signals and assign priority]
    E --> F[Analyze sentiment]
    F --> G[Generate summary]
    G --> H[Collect analysis warnings]
    H --> I[Insert submitted ticket and analysis]
    I --> J{Database insert successful?}
    J -->|No| K[Return submission error]
    J -->|Yes| L[Return ticket, analysis, warnings]
    L --> M[Human confirms categories / priority]
    M --> N[Save accepted resolution when approved]
    N --> O[Update ticket status as work progresses]
```

### 9.4 Persistence model

The current ticket-management route reads and writes `submitted_tickets`. Human category confirmations are recorded in `classification_confirmations`. The Knowledge Base is a separate retrieval corpus in `knowledge_base`; it is not the submitted-ticket table.

The reviewed routes also use `recommendation_feedback` for Knowledge Base feedback. Database migrations and the live database schema should be consulted for the authoritative column definitions and constraints; this document does not replace the schema.

## 10. API structure

The API router is assembled in `backend/app/api/router.py`. The route modules are mounted under the `/api` prefix. The following endpoint paths are taken from route decorators in the inspected source.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/classify-category` | BART category and scope classification |
| POST | `/api/analyze-sentiment` | Sentiment analysis |
| POST | `/api/analyze-priority` | Priority signal / priority analysis |
| POST | `/api/knowledge-base/recommend` | Classification, KB retrieval, and team recommendation pipeline |
| POST | `/api/knowledge-base/feedback` | Save feedback for KB recommendations |
| POST | `/api/classification/confirm` | Classification confirmation workflow |
| POST | `/api/summarize-ticket` | Generate ticket summary |
| POST | `/api/tickets` | Submit and analyze one ticket |
| GET | `/api/tickets` | List submitted tickets with pagination and optional source/batch filters |
| GET | `/api/tickets/{ticket_id}` | Retrieve a submitted ticket |
| POST | `/api/tickets/{ticket_id}/accepted-resolutions` | Save an accepted resolution |
| PATCH | `/api/tickets/{ticket_id}/status` | Update ticket status |
| POST | `/api/tickets/{ticket_id}/confirm-classification` | Save human-confirmed categories |
| POST | `/api/tickets/{ticket_id}/confirm-priority` | Save confirmed priority signals and recalculated priority |
| POST | `/api/tickets/bulk-upload` | Upload tickets in CSV format |
| GET | `/api/tickets/batches` | List upload batches |
| GET | `/api/tickets/batches/{batch_id}` | Retrieve batch details |
| GET | `/api/tickets/batches/{batch_id}/export` | Export batch results |

FastAPI's interactive API documentation is normally available at `/docs` when the backend is running. Request schemas and exact response fields should be checked in the route and Pydantic schema modules because they can evolve independently of this overview.

### 10.1 API routing structure

```mermaid
flowchart TD
    APP[FastAPI application] --> ROOT[API router]
    ROOT --> ANALYSIS[analysis.py]
    ROOT --> SENT[sentiment.py]
    ROOT --> PRIORITY[priority.py]
    ROOT --> KB[knowledge_base.py]
    ROOT --> FEEDBACK[recommendation_feedback.py]
    ROOT --> CONF[classification_confirmation.py]
    ROOT --> SUMMARY[summarization.py]
    ROOT --> BULK[bulk_upload.py]
    ROOT --> TICKETS[tickets.py]
    TICKETS --> SERVICE[ticket_service.py]
    SERVICE --> ENGINE[AI engine modules]
    SERVICE --> DB[(PostgreSQL)]
```

## 11. Model evaluation and recorded results

This section combines previously recorded evaluation evidence with the classification evaluation completed on 19 December 2026. The classification results below were calculated from the saved 120-ticket synthetic evaluation run and its final retry-corrected predictions. Dataset scope and limitations are stated alongside the results.

### 11.1 Sentiment model comparison

The existing `docs/sentiment_analysis/sentiment_model_evaluation.md` records a 30-sample synthetic comparison:

| Model | Correct samples | Accuracy on this 30-sample set |
|---|---:|---:|
| CardiffNLP baseline | 24 / 30 | 80.00% |
| Horizon Labs sentiment model | 29 / 30 | 96.67% |

The same document records a 507-ticket comparison with 432/507 (85.21%) model agreement, but those tickets did not have human-verified sentiment labels. Agreement is not accuracy. It also records a six-ticket manual spot check matching provisional Neutral labels. These are preliminary, small-sample observations and should not be treated as representative production performance.

### 11.2 Historical retrieval experiment

The existing `docs/dataset_analysis/retrieval_model_evaluation.md` describes an earlier historical-ticket retrieval experiment with seven queries and 35 candidate pairs, using manually assigned relevance grades. It compares the embedding retriever with an experimental Cross-Encoder reranker.

| Metric | Embedding retriever | Experimental reranker |
|---|---:|---:|
| Mean nDCG@5 | 0.7971 | 0.8359 |
| Top-1 fully relevant rate | 0.2857 | 0.4286 |
| Mean Precision@5 | 0.2857 | 0.2857 |

The query set is small and the relevance judgements are manual. These figures describe that historical experiment only. They are **not** measured performance results for the current Knowledge Base retrieval pipeline. The current pipeline source inspected here does not invoke the Cross-Encoder reranker.

### 11.3 Ticket classification evaluation

**Evaluation date:** 19 December 2026  
**Dataset:** `data/evaluation/classification_evaluation.csv`  
**Sample size:** 120 synthetic support tickets, with 15 tickets in each of the eight supported categories.

The evaluation compared the BART zero-shot classifier with the Gemini structured classifier. Primary-category accuracy and macro-F1 were calculated against the expected primary label. For Gemini, a separate category-identification measure also counted a ticket as identified when its expected category appeared either as the primary category or in the returned secondary categories. This secondary measure is not standard single-label accuracy and should not be compared directly with primary accuracy.

#### Overall results

| Metric | BART | Gemini |
|---|---:|---:|
| Evaluation tickets | 120 | 120 |
| Correct primary predictions | 86 | 113 |
| Primary accuracy | 71.67% | **94.17%** |
| Primary macro F1 | 0.7093 | **0.9404** |
| Category identified (primary or secondary) | 86 | 117 |
| Category-identification accuracy | 71.67% | **97.50%** |
| Correct secondary-only identifications | 0 | 4 |
| Average API/model-call latency | 5.2640 s | 1.3172 s |
| Out-of-scope predictions | 1 | 0 |
| Final prediction errors | 0 | 0 |

Gemini's primary accuracy was 22.50 percentage points higher than BART's on this synthetic evaluation set. The latency values represent average measured processing time per model call; they exclude the deliberate inter-request delay used to respect Gemini free-tier request limits and are not total batch completion times.

#### Gemini per-category results

| Category | Precision | Recall | F1-score | Support |
|---|---:|---:|---:|---:|
| Technical Issue | 0.92 | 0.73 | 0.81 | 15 |
| Payment / Billing | 0.88 | 1.00 | 0.94 | 15 |
| Account / Authentication | 0.93 | 0.93 | 0.93 | 15 |
| Application Performance | 1.00 | 1.00 | 1.00 | 15 |
| Data / Reporting Issue | 1.00 | 1.00 | 1.00 | 15 |
| General Inquiry | 1.00 | 0.87 | 0.93 | 15 |
| Feature Request | 1.00 | 1.00 | 1.00 | 15 |
| Other | 0.83 | 1.00 | 0.91 | 15 |
| **Macro average** | **0.95** | **0.94** | **0.94** | **120** |

Application Performance, Data / Reporting Issue, and Feature Request achieved an F1-score of 1.00 in this sample. Technical Issue had the lowest F1-score (0.81), with 11 of 15 tickets correctly assigned as the primary category. Some Technical Issue tickets were predicted as Other, and two General Inquiry tickets were predicted as Payment / Billing.

#### Gemini primary-category confusion matrix

Rows are expected categories and columns are predicted categories. The order is Technical Issue, Payment / Billing, Account / Authentication, Application Performance, Data / Reporting Issue, General Inquiry, Feature Request, Other.

```text
[[11  0  1  0  0  0  0  3]
 [ 0 15  0  0  0  0  0  0]
 [ 1  0 14  0  0  0  0  0]
 [ 0  0  0 15  0  0  0  0]
 [ 0  0  0  0 15  0  0  0]
 [ 0  2  0  0  0 13  0  0]
 [ 0  0  0  0  0  0 15  0]
 [ 0  0  0  0  0  0  0 15]]
```

#### API availability and retry handling

The initial Gemini evaluation encountered five temporary HTTP 503 `UNAVAILABLE` responses caused by model demand. These were recorded as errors rather than silently excluded. A separate retry run targeted only the five failed ticket IDs; all five retry calls succeeded and returned the expected primary categories. The final saved Gemini prediction file contains 120 `classified` records and zero errors. The original pre-retry prediction file was preserved as `gemini_predictions_before_retry.csv`.

#### Evaluation artifacts

The final outputs are stored under `data/evaluation/classification_results/`:

- `bart_predictions.csv`
- `gemini_predictions.csv`
- `gemini_predictions_before_retry.csv` — original full-run snapshot before retry
- `model_comparison.csv`
- `classification_metrics.csv`

The evaluation script and retry script are `ai_engine/classification/evaluation/evaluate_classification_metrics.py` and `ai_engine/classification/evaluation/retry_failed_gemini.py`, respectively.

#### Interpretation and limitations

The 120-ticket dataset is synthetic and balanced, with only 15 examples per category. These results demonstrate performance on this evaluation set, not guaranteed performance on real customer traffic. The category-identification measure includes secondary-category matches and must be reported separately from primary-category accuracy. Gemini's external API can experience temporary availability failures; retrying recovered all five failures in this run, but this does not guarantee future availability.

### 11.4 Curated priority signal and end-to-end evaluation

**Evaluation dataset:** `data/evaluation/priority_results/curated_priority_evaluation_final.csv`  
**Prediction file:** `data/evaluation/priority_results/final_gemini_signal_predictions.csv`  
**Signal metrics:** `data/evaluation/priority_results/final_priority_signal_metrics.csv`  
**Sample size:** 25 manually curated synthetic ticket scenarios, with five expected examples for each final priority (Critical, High, Medium, Low, and Review).

The final annotations were reviewed and corrected for evidence that was not explicitly stated in ticket descriptions. The final review applied nine signal-label corrections across the dataset; no expected priority labels were changed. The earlier source and audited annotation files were retained separately. The labels were prepared with AI assistance and have not been independently validated by support-domain experts. They are therefore an evaluation reference set, not independent ground truth.

#### Gemini signal extraction

The evaluation called the same production signal-extraction function used by the application. The production prompt and priority engine were not modified for this evaluation. All 25 model calls completed successfully in the final run.

| Signal | Correct fields | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---:|---:|---:|---:|---:|
| Security | 17 / 25 | 68.00% | 0.7500 | 0.6630 | 0.6974 |
| Scope | 24 / 25 | 96.00% | 0.9792 | 0.9643 | 0.9699 |
| Severity | 23 / 25 | 92.00% | 0.8750 | 0.9416 | 0.8855 |
| Business impact | 16 / 25 | 64.00% | 0.7463 | 0.6324 | 0.5956 |
| Workaround | 25 / 25 | 100.00% | 1.0000 | 1.0000 | 1.0000 |

Across all five signals, 105 of 125 individual fields agreed with the expected annotations (84.00%). All five signals matched exactly for 11 of 25 tickets (44.00%). Average extraction latency was 4.453 seconds per ticket. There were zero failed or pending extractions in the final run.

These are field-level and exact-record agreement measures against the curated AI-assisted annotations. The 84.00% figure is **not** an independently measured real-world model accuracy.

The main observed disagreements were:
- **Security:** the model sometimes returned `No` where the expected annotation was `Unknown`. An absence of security evidence in a ticket does not establish that the issue is unrelated to security.
- **Business impact:** the model sometimes interpreted an `Important` impact as `Critical`, and sometimes returned `Unknown` instead of `Non-critical` or `None`.
- **Severity:** two records differed, including one `Total outage` annotated as `Degraded` and one unclear complaint for which the model returned `Degraded`.
- Scope and workaround had the strongest agreement in this sample.

#### Deterministic rule validation

The separate rule-validation script, `ai_engine/priority/evaluation/validate_curated_priority_dataset.py`, supplied the expected signal values to the deterministic priority engine. It reported 25 correct outcomes out of 25 (100.00%), with five examples in each priority class.

This validates that the implemented rules produce the expected result for these curated signal combinations. It does not validate Gemini's ability to extract those signals, nor does it establish real-world priority accuracy.

#### End-to-end priority outcomes using Gemini-extracted signals

For a second evaluation, the actual predicted signal values from the final Gemini prediction CSV were passed through the current deterministic priority rules, using the ticket category where the rule engine requires it. The resulting priority was compared with the expected priority label.

| Expected priority | Correct outcomes | Agreement |
|---|---:|---:|
| Critical | 5 / 5 | 100.00% |
| High | 1 / 5 | 20.00% |
| Medium | 5 / 5 | 100.00% |
| Low | 5 / 5 | 100.00% |
| Review | 4 / 5 | 80.00% |
| **Overall** | **20 / 25** | **80.00%** |

The resulting confusion matrix uses the class order Low, Medium, High, Critical, Review. Rows are expected outcomes and columns are outcomes produced using Gemini-extracted signals.

```text
             Predicted
Expected       Low  Medium  High  Critical  Review
Low              5       0     0         0       0
Medium           0       5     0         0       0
High             0       0     1         4       0
Critical         0       0     0         5       0
Review           0       1     0         0       4
```

Four High-priority scenarios were assigned Critical because Gemini extracted `Critical` business impact where the curated expected signal was `Important`. One Review scenario was assigned Medium because an unclear complaint was extracted as a `Degraded` functional failure. The deterministic engine applied its configured rules to those extracted values; these five differences arose before or at the signal interpretation stage, rather than from a mismatch in the rule-validation test.

#### Interpretation and limitations

The results separate two stages: the rule engine matched all 25 curated expected signal combinations, while the complete Gemini-signal-to-priority path matched 20 of 25 expected priority labels. This indicates that signal extraction, particularly business-impact interpretation, is the main source of disagreement in this sample.

The 25 scenarios are small, curated, synthetic, and AI-assisted. The results are useful for checking implementation behavior and identifying error patterns, but they are not statistically representative of live support traffic and are not independent expert-labelled ground truth. Independent annotation by qualified support-domain reviewers would be needed for a stronger real-world accuracy claim.

No prompt or priority-engine code change was made as a result of this evaluation. The existing implementation was retained; the observed disagreements are documented as evaluation findings rather than used to tune the prompt or alter expected labels.

### 11.5 Evaluation gaps and recommended metrics

The classification benchmark above is now available, but the other components still require separate, reproducible labelled evaluations. In particular, the priority label consistency check is not a measurement of Gemini's signal-extraction accuracy, and historical retrieval experiments are not measurements of the current Knowledge Base pipeline.

| Component | Recommended evaluation |
|---|---|
| Knowledge Base retrieval | Representative queries with graded relevance; Precision@K, Recall@K, MRR, nDCG@K |
| Priority signal extraction | Human-verified labels for each extracted signal; per-signal accuracy and class-level precision/recall/F1 |
| Deterministic priority mapping | Unit tests over labelled signal combinations and expected priority outcomes; per-priority confusion matrix on a representative labelled set |
| Sentiment | Larger representative human-labelled sample; macro-F1 and per-class metrics |
| Team recommendation | Human-approved routing labels; top-1/top-3 accuracy and acceptance rate |
| Summarization | Human review of factuality, completeness, relevance, and unsupported claims |
| Operations | Median/p95 latency, failure rate, retry rate, and behavior under API throttling |

Each future evaluation should record the dataset version, sample count, labelling method, model identifier, run date, split strategy, and metric definitions.
## 12. Security, reliability, and limitations

- API keys and credentials must be provided through environment configuration (for example, `GEMINI_API_KEY`); never commit secret values.
- BART is configured for CPU inference, which may affect latency.
- Gemini-backed features depend on an external API and can fail, return empty output, or encounter throttling. The team recommender has bounded retries for selected HTTP status codes.
- Model outputs can be wrong, especially for ambiguous, incomplete, multi-issue, or out-of-domain tickets.
- Semantic similarity does not guarantee matching root causes or interchangeable resolutions.
- The Knowledge Base threshold is a code-level decision boundary, not a calibrated probability.
- Sentiment must not be interpreted as severity or priority.
- Human review and confirmation remain important for classification disagreements, uncertain priority, and resolution acceptance.
- The sentiment model wrapper source was missing from the inspected GitHub tree; see Section 6.
- No latency, load, or end-to-end reliability benchmark is claimed in this document.

## 13. Source files used to prepare this document

The implementation description was checked against the following repository paths:

- `frontend/package.json`
- `requirements.txt`
- `backend/app/api/router.py`
- `backend/app/api/routes/analysis.py`
- `backend/app/api/routes/sentiment.py`
- `backend/app/api/routes/priority.py`
- `backend/app/api/routes/knowledge_base.py`
- `backend/app/api/routes/recommendation_feedback.py`
- `backend/app/api/routes/classification_confirmation.py`
- `backend/app/api/routes/summarization.py`
- `backend/app/api/routes/bulk_upload.py`
- `backend/app/api/routes/tickets.py`
- `backend/app/schemas/ticket.py`
- `backend/app/services/ticket_service.py`
- `ai_engine/classification/category_classifier.py`
- `ai_engine/classification/gemini_classifier.py`
- `ai_engine/classification/prompt_library.py`
- `ai_engine/knowledge_base/embedding_generator.py`
- `ai_engine/knowledge_base/retriever.py`
- `ai_engine/knowledge_base/pipeline.py`
- `ai_engine/priority/gemini_extractor.py`
- `ai_engine/priority/priority_engine.py`
- `ai_engine/priority/prompt_library.py`
- `ai_engine/team_recommendation/team_recommender.py`
- `ai_engine/summarization/ticket_summarizer.py`
- `ai_engine/sentiment/sentiment_analyzer.py`
- `docs/api_documentation.md`
- `docs/dataset_analysis/retrieval_model_evaluation.md`
- `docs/sentiment_analysis/sentiment_model_evaluation.md`

---
*This document is an implementation-oriented overview. When code, model configuration, database schema, or API contracts change, update this document alongside the relevant source and evaluation records.*
