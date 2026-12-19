# SupportIQ — Solution Architecture and Technical Design Document

**Project:** Support Ticket Intelligence & Resolution Recommendation System (SupportIQ)  
**Document:** Solution Architecture and Technical Design  
**Status:** Implementation-aligned technical handover  
**Repository:** `mayuri-gaikwad5/Support-Ticket-Intelligence`

---

## 1. Introduction

### 1.1 Project overview

SupportIQ is an AI-assisted support-ticket analysis application. It accepts support requests, analyses ticket text, stores the ticket and generated insights, and presents the results to a support operator for review and action.

The application combines a React frontend, a FastAPI backend, a PostgreSQL database with pgvector, and an AI/ML layer. Its purpose is to reduce manual effort in understanding incoming tickets and to provide consistent decision-support information. The system does not replace a support agent: classifications, impact signals, priorities, and recommendations remain reviewable, and human confirmations can be recorded.

### 1.2 Problem statement

Support teams receive requests that vary in wording, completeness, urgency, and technical subject. Manually interpreting each request can require repeated effort to:
- identify the issue category and related categories;
- understand customer sentiment and the main ticket facts;
- assess operational impact and assign a priority;
- locate related knowledge-base issues or resolutions;
- identify the team best positioned to handle the request; and
- maintain ticket records and review decisions.

A system that combines these tasks in one workflow can help operators understand tickets more quickly. However, model outputs can be uncertain or incorrect, so the application must preserve the original ticket, expose analysis results, support human review, and handle unavailable AI services.

### 1.3 Proposed solution

SupportIQ processes a submitted ticket through a coordinated pipeline:
1. Validate the ticket fields.
2. Run category analysis using BART and Gemini through the knowledge-base analysis pipeline.
3. Retrieve similar knowledge-base issues using sentence embeddings and pgvector.
4. Ask Gemini to extract five priority-impact signals.
5. Apply deterministic business rules to assign a priority or request review.
6. Analyse sentiment using the configured sentiment model.
7. Generate a concise ticket summary using Gemini.
8. Generate a team recommendation using Gemini and configured team responsibilities.
9. Persist the ticket and available analysis results in PostgreSQL.
10. Return the saved ticket, analysis results, and any warnings to the frontend.

The pipeline isolates failures for several analysis stages: if an AI analysis stage fails, the service records a warning and can still attempt to save the ticket with partial analysis. A database persistence failure is treated as a request failure.

### 1.4 Scope

**Included in the implemented application**
- Manual ticket submission and ticket listing/detail views.
- AI-assisted category classification and human category confirmation.
- Sentiment analysis.
- Gemini priority-signal extraction and deterministic priority assignment.
- Human confirmation of priority signals.
- AI-generated ticket summaries.
- Knowledge-base similarity search and recommendations.
- Team recommendations.
- CSV bulk ticket upload, batch history/detail, and batch export.
- Ticket status updates and accepted-resolution recording.
- Backend health endpoints and automated backend/API tests.

**Outside the currently verified scope**
- Autonomous ticket resolution or automatic execution of recommended fixes.
- A production-grade service-level agreement or guaranteed AI response time.
- A fully validated production model benchmark based on a large human-labelled real-ticket corpus.
- A verified cloud production deployment, autoscaling configuration, or high-availability topology.
- A claim that AI recommendations are always correct or can replace human approval.

### 1.5 Constraints and assumptions

- External Gemini inference requires valid credentials, network access, and model availability.
- Local model inference requires the relevant Python packages and model artifacts to be available.
- PostgreSQL and the pgvector extension must be installed and configured.
- The current frontend CORS configuration explicitly permits the local Vite origin `http://localhost:5173`; other deployed origins require configuration changes.
- The evaluation evidence is described in the companion [Testing and Evaluation Report](TESTING_AND_EVALUATION_REPORT.md). Synthetic test performance must not be interpreted as guaranteed production accuracy.

---

## 2. Requirement analysis

### 2.1 Functional requirements

| ID | Requirement | Implemented behaviour |
|---|---|---|
| FR-01 | Submit a support ticket | Accept title, description, customer name, and customer email; validate required fields and lengths. |
| FR-02 | Analyse ticket category | Produce BART and Gemini category outputs, including Gemini primary/secondary categories and classification status where available. |
| FR-03 | Review category | Allow an operator to confirm primary and secondary categories; persist a confirmation record. |
| FR-04 | Analyse sentiment | Return a sentiment label and score from the configured sentiment model. |
| FR-05 | Extract priority signals | Extract security, scope, severity, business impact, and workaround values. |
| FR-06 | Assign ticket priority | Apply deterministic rules and return a priority or Review status with reason/rule metadata. |
| FR-07 | Confirm priority signals | Accept reviewed signals, validate them through the priority engine, and persist confirmed signals and the recalculated priority. |
| FR-08 | Summarize ticket | Generate a summary from the original ticket and available category/issue context. |
| FR-09 | Retrieve similar knowledge | Return ranked knowledge-base matches and a pipeline status based on the configured similarity threshold. |
| FR-10 | Recommend a team | Return a structured primary/additional team recommendation with explanation/evidence, subject to output validation. |
| FR-11 | Manage tickets | List and retrieve tickets, update ticket status, and save accepted resolutions. |
| FR-12 | Bulk upload | Validate and process CSV ticket rows, track each row outcome, and store upload-batch metadata. |
| FR-13 | Review/export batches | List batches, retrieve batch details, and export processed ticket data as CSV. |
| FR-14 | Provide service status | Expose root and health endpoints for basic service availability checks. |

### 2.2 Non-functional requirements

| Area | Requirement / design approach |
|---|---|
| Input validation | Pydantic request schemas enforce required fields, data types, and length/range constraints. |
| Reliability | Analysis stages use separate exception handling so one model failure can result in partial analysis rather than automatically discarding the ticket. |
| Data persistence | PostgreSQL stores tickets, analysis outputs, confirmation records, upload batches, and knowledge-base data. |
| Retrieval performance | pgvector supports vector similarity queries; retrieval limits are bounded (top-k 1–10, default 5). |
| Model integration | External Gemini calls and local model inference are isolated in AI-engine modules rather than embedded in React components. |
| Maintainability | FastAPI routes, service logic, schemas, repositories/database access, and AI-engine capabilities are separated by responsibility. |
| Traceability | Ticket identifiers, upload batch IDs, source row numbers, timestamps, model outputs, and human confirmation records support review. |
| Security | Credentials belong in environment configuration and must not be committed. Customer data and exported ticket data must be handled as sensitive operational information. |
| Usability | The frontend provides ticket, analysis, similar-ticket, bulk-upload, and dashboard-oriented workflows. |
| Observability | Backend logging records exceptions; API responses include warnings when ticket analysis is partial. |

### 2.3 Major application workflows

**Manual ticket workflow**
1. Operator enters ticket and customer details in the frontend.
2. React sends a request to FastAPI.
3. FastAPI validates the request and invokes the ticket service.
4. The service runs the analysis stages and collects warnings.
5. The service inserts the ticket and analysis into PostgreSQL.
6. The API returns the ticket, analysis, and warnings.
7. The frontend displays the result for operator review.

**Human confirmation workflow**
1. Operator reviews the predicted category or priority signals.
2. Frontend sends the confirmed values to the relevant confirmation endpoint.
3. Backend validates the values and recalculates priority where applicable.
4. Backend stores the confirmation and updates the submitted ticket.
5. Updated values are returned to the frontend.

**CSV bulk-upload workflow**
1. Operator uploads a CSV file.
2. Backend checks file extension, UTF-8 encoding, required columns, file size, and row count.
3. Backend creates an upload-batch record.
4. Each row is validated, checked for duplicates, and processed through the ticket service.
5. Successful, failed, and skipped rows are counted and stored in the batch summary.
6. The frontend can view batch history/details and download the batch export.

---

## 3. Technology stack

| Layer | Technology | Purpose and justification |
|---|---|---|
| Programming language | Python 3.12.3 | Backend APIs, AI/ML orchestration, data processing, and evaluation scripts. |
| Frontend | React 19 | Component-based user interface for ticket operations and analysis views. |
| Frontend tooling | Vite 7 | Local development server and frontend build tooling. |
| Backend framework | FastAPI 0.166.0 | Typed HTTP API, request validation integration, route modularity, and API documentation support. |
| API/schema validation | Pydantic | Validates ticket submissions and other request payloads. |
| Database | PostgreSQL 19 | Persistent relational storage for tickets, batches, confirmations, feedback, and knowledge-base records. |
| Vector search | pgvector 1.0.0 | Stores/searches embeddings using vector similarity operations. |
| Python database driver | psycopg | PostgreSQL connections, parameterized queries, row mapping, and JSONB handling. |
| LLM service | Google Gemini via `google-genai` | Category analysis, priority-signal extraction, summarization, and team recommendation. The configured default model is `gemini-3.5-flash-lite`. |
| Zero-shot classification | Hugging Face Transformers; `facebook/bart-large-mnli` | BART-based ticket category prediction and model comparison. |
| Sentiment analysis | `Horizon-Labs/multilingual-sentiment-small` | Configured production sentiment model for positive, neutral, and negative sentiment analysis. |
| Embeddings | Sentence Transformers; `sentence-transformers/all-MiniLM-L6-v2` | Converts ticket and knowledge-base text into normalized 384-dimensional vectors for similarity retrieval. |
| Frontend charting | Recharts | Dashboard data visualisation. |
| Testing | pytest and API test clients | Unit/integration/API verification and AI/ML evaluation support. |
| Version control | Git and GitHub | Source control and technical documentation storage. |

### 3.1 Stack selection rationale

- **FastAPI + Pydantic** provide a clear boundary between HTTP input validation and business logic.
- **React + Vite** support a responsive, modular single-page frontend and a straightforward local development workflow.
- **PostgreSQL** provides durable structured records, while **pgvector** enables semantic retrieval without requiring a separate vector database.
- **Gemini** is used for language tasks requiring contextual interpretation and structured generation.
- **BART** provides a separate classification model for comparison rather than making the category pipeline dependent on one model alone.
- **Sentence Transformers** provide local embedding generation for knowledge-base retrieval.
- **A deterministic priority engine** keeps final priority assignment rule-based and auditable after Gemini extracts the input signals. Sentiment is intentionally excluded from priority assignment.

---

## 4. System architecture

### 4.1 High-level architecture

The diagram below is intentionally simplified and enlarged for readability. It presents the five logical application layers as a left-to-right flow. Each layer is represented by one large component group instead of many small nodes. External Gemini inference and the PostgreSQL vector-search capability are shown as supporting services.

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontSize":"18px","fontFamily":"Arial"},"flowchart":{"nodeSpacing":70,"rankSpacing":95,"curve":"linear"}}}%%
flowchart LR
    USER(["Support operator"])

    subgraph UI["1. PRESENTATION LAYER"]
        direction TB
        FRONT["React 19 + Vite<br/><br/>Ticket submission<br/>Ticket list and details<br/>AI insights and human review"]
    end

    subgraph API["2. API LAYER"]
        direction TB
        FAST["FastAPI<br/><br/>Central API router<br/>Request validation<br/>HTTP JSON and CSV endpoints"]
    end

    subgraph APP["3. APPLICATION LAYER"]
        direction TB
        SERVICE["Ticket service<br/><br/>Analysis orchestration<br/>Result assembly<br/>Warning and error handling<br/>Persistence coordination"]
    end

    subgraph ML["4. AI / ML PROCESSING LAYER"]
        direction TB
        MODELS["Category classification<br/>BART + Gemini<br/><br/>Sentiment analysis<br/>Pretrained sentiment model<br/><br/>Priority signals: Gemini<br/>Priority assignment: Python rules<br/><br/>Summarization and team recommendation: Gemini<br/><br/>Knowledge retrieval: Sentence Transformers"]
    end

    subgraph DATA["5. DATA LAYER"]
        direction TB
        STORE[("PostgreSQL 19<br/><br/>Ticket and analysis records<br/>Knowledge-base records")]
        VECTOR["pgvector extension<br/>384-dimensional embeddings<br/>Cosine-similarity search"]
        STORE --- VECTOR
    end

    GEMINI(["External Google Gemini API"])

    USER -->|"Ticket and review actions"| FRONT
    FRONT <-->|"HTTP request / response"| FAST
    FAST -->|"Validated request"| SERVICE
    SERVICE <-->|"Analysis inputs and results"| MODELS
    SERVICE <-->|"Read / write records"| STORE
    MODELS <-->|"Vector search"| VECTOR
    MODELS <-->|"Prompt / generated response"| GEMINI
    FAST -->|"Response to browser"| FRONT
    FRONT -->|"Results for operator"| USER

    classDef layer fill:#eaf2fb,stroke:#315d88,stroke-width:2px,color:#142f4b
    classDef store fill:#edf5ed,stroke:#47734b,stroke-width:2px,color:#1d3b20
    classDef external fill:#fff2df,stroke:#a66b19,stroke-width:2px,color:#58380b
    class FRONT,FAST,SERVICE,MODELS layer
    class STORE,VECTOR store
    class USER,GEMINI external
```

**How to read the flow:** The operator submits or reviews a ticket in the frontend. FastAPI validates the request and passes it to the ticket service. The service coordinates the AI/ML components, receives their outputs, and stores the ticket and analysis records in PostgreSQL. The retrieval component queries the knowledge-base embeddings through pgvector. Gemini-powered components communicate with the external Gemini API. The backend returns the available results to the frontend for display and human review.

**Layer boundary:** These are logical responsibilities within the application, not five separate deployed servers. The AI/ML components provide analysis; the ticket service remains responsible for orchestration, persistence coordination, and assembling the API response. Human confirmation remains part of the operator workflow.

**Viewing tip:** Open the Mermaid diagram in GitHub's rendered Markdown view and use the image's open/zoom controls if the browser still scales it to fit the page. The larger font and reduced number of nodes are intended to make the diagram readable without relying on zoom.

### 4.2 Major components and responsibilities

| Component | Responsibility |
|---|---|
| React frontend | Collects user input, displays tickets and AI analysis, supports human confirmation, and provides bulk-upload/batch workflows. |
| FastAPI application | Creates the API application, configures CORS, includes the central API router, and exposes root/health endpoints. |
| API route modules | Define HTTP endpoints for ticket analysis, sentiment, priority, summarization, knowledge-base operations, feedback, confirmations, ticket management, and bulk upload. |
| Ticket service | Orchestrates ticket analysis, captures per-stage warnings, persists ticket data, and constructs the submission response. |
| AI-engine modules | Encapsulate classification, Gemini extraction/generation, sentiment, priority rules, embeddings, retrieval, and team recommendation. |
| PostgreSQL | Stores submitted tickets and associated outputs, upload batches, confirmation records, feedback, and knowledge-base data. |
| pgvector | Performs vector similarity search over knowledge-base embeddings. |
| Gemini service | Provides generative model outputs for the configured AI tasks. |

### 4.3 Ticket submission data flow

```mermaid
sequenceDiagram
    actor Operator
    participant UI as React frontend
    participant API as FastAPI
    participant TS as Ticket service
    participant AI as AI engine
    participant DB as PostgreSQL / pgvector
    participant GM as Gemini API

    Operator->>UI: Submit ticket
    UI->>API: POST /api/tickets
    API->>API: Validate request with Pydantic
    API->>TS: process_ticket(request)
    TS->>AI: Category and knowledge-base analysis
    AI->>GM: Classification / team recommendation calls
    GM-->>AI: Model response
    AI->>DB: Embedding similarity retrieval
    DB-->>AI: Ranked knowledge-base matches
    TS->>GM: Extract priority signals and generate summary
    GM-->>TS: Structured signals and summary
    TS->>AI: Determine priority using deterministic rules
    AI-->>TS: Priority, reason, and rule
    TS->>AI: Sentiment inference
    AI-->>TS: Sentiment and score
    TS->>DB: Insert ticket and analysis fields
    DB-->>TS: Saved ticket identifiers and timestamps
    TS-->>API: Ticket, analysis, warnings
    API-->>UI: JSON response
    UI-->>Operator: Display ticket analysis
```

*The sequence shows the logical processing flow. Individual analysis stages are guarded independently in the ticket service; actual external calls occur only for the relevant AI tasks.*

### 4.4 AI/ML processing flow

```mermaid
flowchart TD
    A[Ticket description] --> B[Text validation and normalization]
    B --> C[BART category inference]
    B --> D[Gemini category analysis]
    B --> E[Gemini priority signal extraction]
    E --> F[Validate five allowed signal fields]
    F --> G[Deterministic priority rules]
    B --> H[Sentiment model inference]
    B --> I[Gemini ticket summarization]
    B --> J[Sentence Transformer embedding]
    J --> K[pgvector cosine similarity search]
    K --> L[Threshold and top-k recommendation]
    C --> M[Combine analysis results]
    D --> M
    G --> M
    H --> M
    I --> M
    L --> M
    M --> N[Team recommendation and persistence]
```

### 4.6 Architecture views for technical handover

The high-level diagram above explains the main runtime layers. The following views separate user interaction, application boundaries, internal processing, persistence, and operational workflows. Each diagram answers a different architecture question; they are complementary rather than duplicate drawings.

#### 4.6.1 System context — who interacts with SupportIQ?

```mermaid
flowchart LR
    OP[Support operator]
    SYS[SupportIQ application]
    GEM[Google Gemini API]
    PG[(PostgreSQL + pgvector)]
    MODEL[Local pretrained models]
    OP -->|Submit tickets, review insights, confirm decisions| SYS
    SYS -->|Prompt and structured inference request| GEM
    GEM -->|Generated analysis| SYS
    SYS -->|Read and write ticket and knowledge data| PG
    PG -->|Ticket records and similar knowledge results| SYS
    SYS -->|Local inference| MODEL
    MODEL -->|Predictions, sentiment and embeddings| SYS
```

**How to explain it:** “The operator uses SupportIQ through the web application. SupportIQ is the system boundary. It calls Gemini for language-generation tasks, uses local pretrained models for classification, sentiment and embeddings, and stores application data in PostgreSQL with pgvector. The browser does not connect directly to the database or AI provider.”

#### 4.6.2 Container view — what runs as separate application parts?

```mermaid
flowchart TB
    subgraph Browser["User environment"]
        UI["React 19 + Vite frontend"]
    end
    subgraph Server["Backend application environment"]
        HTTP["FastAPI application and route modules"]
        SERVICE["Ticket service"]
        ENGINE["AI engine modules"]
        RULES["Deterministic priority engine"]
    end
    subgraph Data["Data environment"]
        DB[("PostgreSQL")]
        VECTOR[("pgvector embeddings")]
    end
    subgraph External["External inference provider"]
        GEM["Gemini API"]
    end
    subgraph Local["Local model runtime"]
        BART["BART classifier"]
        SENT["Sentiment model"]
        EMB["Sentence Transformer"]
    end
    UI <-->|HTTP requests and responses| HTTP
    HTTP --> SERVICE
    SERVICE --> ENGINE
    ENGINE --> RULES
    ENGINE <-->|Prompt / response| GEM
    ENGINE --> BART
    ENGINE --> SENT
    ENGINE --> EMB
    SERVICE <-->|Ticket and workflow records| DB
    ENGINE <-->|Vector query and matches| VECTOR
    VECTOR --- DB
```

**How to explain it:** “The frontend is a separate client. FastAPI exposes the API, while the ticket service coordinates application work. The AI engine contains individual capabilities; the priority rules are deterministic and separate from Gemini. PostgreSQL stores operational records, and pgvector supports semantic retrieval. Gemini is an external dependency.”

#### 4.6.3 Component view — how is the backend divided?

```mermaid
flowchart TB
    CLIENT[React client]
    subgraph API["backend/app/api"]
        ROUTER["Central API router"]
        TICKETS["Ticket and confirmation routes"]
        ANALYSIS["Classification / sentiment / priority routes"]
        KB["Knowledge-base and feedback routes"]
        BULK["Bulk-upload and batch routes"]
    end
    subgraph APP["Application layer"]
        SCHEMA["Pydantic schemas"]
        SERVICE["ticket_service.process_ticket"]
    end
    subgraph AI["ai_engine"]
        CLASS["Classification"]
        PRIORITY["Priority extraction and rules"]
        SENTIMENT["Sentiment"]
        SUMMARY["Summarization"]
        RETRIEVAL["Embedding and retrieval"]
        TEAM["Team recommendation"]
    end
    DATABASE[("PostgreSQL + pgvector")]
    GEMINI["Gemini API"]
    CLIENT <-->|HTTP| ROUTER
    ROUTER --> TICKETS
    ROUTER --> ANALYSIS
    ROUTER --> KB
    ROUTER --> BULK
    TICKETS --> SCHEMA
    ANALYSIS --> SCHEMA
    TICKETS --> SERVICE
    SERVICE --> CLASS
    SERVICE --> PRIORITY
    SERVICE --> SENTIMENT
    SERVICE --> SUMMARY
    SERVICE --> RETRIEVAL
    SERVICE --> TEAM
    KB --> RETRIEVAL
    CLASS --> GEMINI
    PRIORITY --> GEMINI
    SUMMARY --> GEMINI
    TEAM --> GEMINI
    SERVICE <-->|SQL / JSONB| DATABASE
    RETRIEVAL <-->|Vector similarity| DATABASE
```

**How to explain it:** “Routes handle HTTP concerns and validate inputs with schemas. The ticket service coordinates the end-to-end submission workflow. Each AI capability is isolated in its own module, which makes it easier to test and replace one capability without putting model logic inside route handlers.”

#### 4.6.4 Data model / entity relationship view

```mermaid
erDiagram
    UPLOAD_BATCHES ||--o{ SUBMITTED_TICKETS : contains
    SUBMITTED_TICKETS ||--o{ CLASSIFICATION_CONFIRMATIONS : has_review_history
    SUBMITTED_TICKETS ||--o{ RECOMMENDATION_FEEDBACK : receives
    KNOWLEDGE_BASE {
        int id
        string issue_code
        string canonical_issue
        string query_variation
        vector embedding
    }
    UPLOAD_BATCHES {
        uuid batch_id
        string filename
        int total_rows
        int successful_rows
        int failed_rows
        int skipped_rows
        string status
        datetime created_at
    }
    SUBMITTED_TICKETS {
        int id
        string ticket_id
        string title
        text description
        string customer_name
        string customer_email
        string status
        jsonb bart_category
        jsonb gemini_category
        jsonb confirmed_category
        jsonb priority_signals
        jsonb confirmed_priority_signals
        string priority
        string sentiment
        text summary
        jsonb team_recommendation
        uuid upload_batch_id
    }
    CLASSIFICATION_CONFIRMATIONS {
        int id
        string ticket_id
        jsonb model_categories
        jsonb confirmed_categories
        datetime created_at
    }
    RECOMMENDATION_FEEDBACK {
        int id
        string ticket_id
        string feedback_type
        text feedback
        datetime created_at
    }
```

**How to explain it:** “Submitted tickets are the central operational records. A CSV upload batch can contain many tickets. A ticket can have multiple category-confirmation history records and recommendation feedback records. Knowledge-base rows are a separate retrieval corpus with embeddings; the diagram does not imply that every ticket has a direct foreign-key relationship to every knowledge-base row.”

*The diagram is a logical relationship view, not a replacement for the database DDL. Confirm exact foreign-key names and cardinalities against the active schema before using this as a physical database specification.*

#### 4.6.5 Category review and human confirmation workflow

```mermaid
sequenceDiagram
    actor Agent as Support operator
    participant UI as React UI
    participant API as FastAPI route
    participant DB as PostgreSQL
    participant REC as Team recommender
    participant GM as Gemini API
    Agent->>UI: Review BART and Gemini categories
    Agent->>UI: Select confirmed primary and secondary categories
    UI->>API: POST /api/tickets/{ticket_id}/confirm-classification
    API->>DB: Load ticket and save confirmation
    DB-->>API: Confirmation persisted
    API->>REC: Recommend team using confirmed categories
    REC->>GM: Generate structured team recommendation
    GM-->>REC: Recommendation response
    REC-->>API: Validated recommendation or unavailable result
    API->>DB: Update ticket recommendation
    API-->>UI: Confirmation result and recommendation status
    UI-->>Agent: Display confirmed category and team result
```

**How to explain it:** “The model prediction is not silently treated as the final human decision. The operator reviews the category and submits a confirmation. The backend stores that confirmation and then uses the confirmed category context for team recommendation. The recommendation can be unavailable if the external model fails, without undoing the saved confirmation.”

#### 4.6.6 Priority decision workflow

```mermaid
flowchart TD
    A[Ticket text] --> B[Gemini extracts five signals]
    B --> C{All fields valid and in allowed values?}
    C -->|No| D[Mark analysis incomplete / require review]
    C -->|Yes| E[Priority rules engine]
    E --> F{Evidence sufficient and rule matched?}
    F -->|No| G[Priority = Review]
    F -->|Yes| H[Assign Low / Medium / High / Critical]
    D --> I[Show result to operator]
    G --> I
    H --> I
    I --> J{Operator confirms or edits signals?}
    J -->|Yes| K[Validate confirmed signals]
    K --> E
    J -->|No| L[Retain prediction for review]
    E --> M[Persist confirmed values and recalculated priority]
```

**How to explain it:** “Gemini extracts facts; it does not choose the final priority. The Python rules engine maps the five validated signals to a priority. If the evidence is missing or ambiguous, the system can return Review. A human can correct the signals and the same deterministic engine recalculates the priority. Sentiment is not part of this decision.”

#### 4.6.7 Knowledge-base retrieval workflow

```mermaid
flowchart TD
    Q[Ticket text or search query] --> E[all-MiniLM-L6-v2 embedding]
    E --> V[Normalized 384-dimensional vector]
    V --> DB[(pgvector knowledge_base)]
    DB --> COS[Cosine-distance similarity search]
    COS --> DEDUP[Rank and keep canonical issue results]
    DEDUP --> TOP[Return top-k results, default 5]
    TOP --> TH{Top similarity >= 0.70?}
    TH -->|Yes| MATCH[Status: candidate_match]
    TH -->|No| REVIEW[Status: manual_review]
    MATCH --> OUT[Return ranked issues and scores]
    REVIEW --> OUT
```

**How to explain it:** “The query is converted into a vector using the same embedding model used for the knowledge base. pgvector ranks stored vectors by cosine similarity. The application returns a limited ranked list and applies a 0.70 threshold to decide whether the result is a candidate match or needs manual review. Similarity is not a guarantee that the suggested article is correct.”

#### 4.6.8 CSV bulk-upload workflow

```mermaid
flowchart TD
    A[Operator selects CSV] --> B[Validate extension, size and encoding]
    B --> C{Valid file?}
    C -->|No| ERR[Reject upload with validation error]
    C -->|Yes| D[Check required columns and maximum 100 rows]
    D --> E{Valid structure?}
    E -->|No| ERR
    E -->|Yes| F[Create upload batch record]
    F --> G[Read each CSV row]
    G --> H{Row valid and not duplicate?}
    H -->|No| I[Record failed or skipped row]
    H -->|Yes| J[Process row through ticket service]
    J --> K{Ticket saved?}
    K -->|No| I
    K -->|Yes| L[Record created ticket and source row]
    I --> M{More rows?}
    L --> M
    M -->|Yes| G
    M -->|No| N[Update batch counts and status]
    N --> O[Show batch detail and enable export]
```

**How to explain it:** “Bulk upload has two validation levels: file-level validation before processing and row-level validation while processing. Each valid row uses the same ticket-processing service as a manual ticket. The batch stores counts and row traceability so the operator can inspect results and export the processed batch.”

#### 4.6.9 Partial failure and persistence behaviour

```mermaid
flowchart TD
    A[Ticket request validated] --> B[Run analysis stages]
    B --> C{An analysis stage fails?}
    C -->|No| D[Collect all analysis outputs]
    C -->|Yes| E[Log failure and add warning]
    E --> F[Continue other eligible analysis stages]
    F --> G[Collect available outputs]
    D --> H[Attempt database insert]
    G --> H
    H --> I{Database insert succeeds?}
    I -->|Yes| J[Return saved ticket and analysis]
    J --> K{Warnings present?}
    K -->|Yes| L[Mark analysis partial]
    K -->|No| M[Mark analysis complete]
    I -->|No| N[Return ticket-save error]
```

**How to explain it:** “An AI provider failure is not automatically a ticket-submission failure. The service records a warning and attempts to continue with other analysis stages, then saves whatever results are available. But the ticket must be persisted: if the database insert fails, the request returns an error instead of claiming the ticket was saved.”

#### 4.6.10 Local deployment topology

```mermaid
flowchart LR
    subgraph Workstation["Developer workstation"]
        BROWSER["Browser"]
        VITE["Vite dev server :5173"]
        API["Uvicorn / FastAPI :8000"]
        MODELS["Local model runtime and model cache"]
        PG[("PostgreSQL :5432 + pgvector")]
        BROWSER --> VITE
        VITE <-->|HTTP / JSON| API
        API --> MODELS
        API <-->|SQL| PG
    end
    API <-->|HTTPS API calls| GEMINI["Google Gemini service"]
```

**How to explain it:** “In the development setup, the browser loads the React app from Vite on port 5173. The app calls FastAPI on port 8000. FastAPI accesses local model runtimes and PostgreSQL, and calls Gemini over the network. This is a local development topology, not a production cloud deployment diagram.”

### 4.7 How to present the diagrams in a review

Use this order when explaining the architecture:
1. **System context:** identify the operator and external dependencies.
2. **Container view:** explain the frontend, backend, AI engine, and database boundaries.
3. **Component view:** explain how FastAPI routes, ticket service, and AI modules are separated.
4. **Ticket sequence:** walk through one ticket from submission to response.
5. **AI/ML flow:** explain each model's role and the deterministic priority boundary.
6. **Database view:** explain what is stored and how ticket/batch/review data relates.
7. **Focused workflows:** explain category confirmation, priority decisions, retrieval, and CSV bulk upload.
8. **Failure and deployment views:** explain partial AI failures, persistence requirements, and the local runtime topology.

For every diagram, explain it in four sentences: **purpose** (what question the diagram answers), **entry point** (where the flow begins), **main path** (what the arrows represent), and **boundary/exception** (what is external, optional, or can fail). Avoid reading every box aloud; focus on why each boundary exists.
 
### 4.5 Data-flow boundaries

- The frontend communicates with the backend through HTTP endpoints; it does not connect directly to PostgreSQL or call Gemini directly.
- The backend validates incoming requests and coordinates the AI engine.
- AI-engine modules return structured Python results to backend services.
- PostgreSQL is the persistence boundary for ticket records and review history.
- pgvector search is performed against the knowledge-base embedding data in PostgreSQL.
- External Gemini requests leave the application boundary; credentials must be held by the backend environment and never exposed to the browser.

---

## 5. AI/ML architecture

### 5.1 AI/ML components

| Capability | Model / algorithm | Role | Output |
|---|---|---|---|
| Ticket category classification | `facebook/bart-large-mnli` | Zero-shot category prediction | Predicted category and score |
| Ticket category classification | Gemini (`gemini-3.5-flash-lite` default) | Contextual category analysis | Primary category, secondary categories, identified issues, and status |
| Sentiment analysis | `Horizon-Labs/multilingual-sentiment-small` | Sentiment inference | Positive, Neutral, or Negative label and score |
| Priority signal extraction | Gemini | Extract evidence-based impact attributes | Security, scope, severity, business impact, workaround |
| Priority assignment | Deterministic Python rules | Convert validated signals and category into an operational priority | Low, Medium, High, Critical, or Review, with reason and rule identifier |
| Ticket summarization | Gemini | Condense ticket facts into a short summary | Summary text |
| Knowledge-base retrieval | `all-MiniLM-L6-v2` embeddings + pgvector cosine similarity | Retrieve semantically related knowledge-base issues | Ranked issue matches and similarity scores |
| Team recommendation | Gemini + configured team responsibilities + response validation | Suggest the most appropriate support team | Primary/additional team suggestions and supporting explanation/evidence |

### 5.2 Preprocessing and input handling

- Ticket title and description are validated at the API boundary. The ticket service trims the description and title before processing/persistence.
- Ticket submission requires title, description, customer name, and customer email. The Pydantic schema constrains title to 3–250 characters, description to 5–5,000 characters, customer name to 2–150 characters, and email field length to 5–255 characters.
- Knowledge-base text is encoded using the Sentence Transformer model. Embeddings are normalized and have 384 dimensions.
- CSV uploads are decoded as UTF-8 (with BOM support), headers are normalized, and required columns are checked before row processing.
- Gemini outputs used by the application are expected in structured formats where required and are validated before being accepted by downstream logic.

### 5.3 Inference and integration workflow

**Classification**
- BART and Gemini produce separate category results.
- The knowledge-base analysis pipeline provides classification outputs alongside retrieval and team recommendation data.
- The ticket service uses the Gemini primary category when Gemini reports a classified status; otherwise it falls back to the BART predicted category for downstream category-dependent processing.
- Human category confirmation is stored separately from the model predictions.

**Priority**
- Gemini extracts five fields: security, scope, severity, business impact, and workaround.
- The priority engine checks that all five fields exist and each value belongs to its allowed set.
- Deterministic rules then assign a priority or return Review where evidence is insufficient, suspected, or conflicting.
- Sentiment is intentionally not an input to the priority rules.
- A human can confirm corrected signals; the backend reruns the deterministic engine and persists the confirmed signals and updated priority.

**Knowledge-base retrieval**
- Ticket text is embedded with `sentence-transformers/all-MiniLM-L6-v2`.
- PostgreSQL/pgvector performs cosine-distance retrieval.
- The knowledge base contains 864 query-variation rows in the evaluated project dataset.
- Retrieval defaults to top 5; the API accepts top_k from 1 through 10.
- The pipeline uses a configured similarity threshold of 0.70 to distinguish a candidate match from manual review. Similarity is a ranking signal, not proof that a result is correct.

**Team recommendation**
- Gemini receives the ticket description and category/issue context together with configured team responsibility information.
- The response is checked against the allowed team names and required structure before use.
- A recommendation may be unavailable if the external model fails; category confirmation can still be saved when its subsequent team recommendation call is unavailable.

### 5.4 Model selection, alternatives, and training status

The selected approaches reflect the different kinds of work performed by SupportIQ. No single model is expected to perform every task.

| Capability | Selected approach | Why this approach was selected | Alternative considered / trade-off |
|---|---|---|---|
| Category classification | Pretrained BART zero-shot classifier plus Gemini contextual classification | BART provides an independent pretrained NLP baseline; Gemini adds contextual interpretation and primary/secondary category output. Comparing both exposes disagreements for review. | A task-specific supervised classifier could be trained if a sufficiently large, representative labelled ticket dataset became available. No such fine-tuning is claimed in this implementation. |
| Sentiment | Pretrained Horizon multilingual sentiment model | Provides a dedicated sentiment prediction model and was compared with a CardiffNLP baseline on labelled synthetic examples. | CardiffNLP was used as a comparison baseline. Rule-based sentiment would be simpler but less capable of interpreting context and multilingual phrasing. |
| Priority signal extraction | Gemini structured extraction | The five signals require interpretation of evidence and context in free-form ticket text. | A supervised multi-output classifier could be considered after collecting a reliable labelled dataset. Keyword rules alone are likely to miss implicit or nuanced evidence. |
| Priority assignment | Deterministic Python rules | The final operational priority must be explainable, reproducible, and inspectable. Separating it from the generative model makes the mapping from validated signals to priority auditable. | A learned priority classifier could be explored with representative, consistently labelled historical tickets, but would be less transparent and is not the implemented approach. |
| Ticket summarization | Gemini generative inference | Produces a concise natural-language summary from ticket facts without requiring a manually maintained template for every issue type. | Extractive templates or sentence-selection methods could produce simpler summaries, but may be less coherent for varied ticket narratives. |
| Knowledge-base retrieval | all-MiniLM-L6-v2 embeddings with pgvector cosine similarity | Semantic vectors can retrieve related issues even when a new ticket uses different wording from stored knowledge-base variations. | PostgreSQL keyword/full-text search is a simpler baseline; a cross-encoder reranker was explored historically but is not the current production retrieval path. |
| Team recommendation | Gemini with configured team responsibilities and response validation | Team routing requires interpreting issue context against descriptions of team responsibilities. | A deterministic category-to-team mapping would be easier to audit but less flexible for tickets that span multiple technical areas. |

**Training status:** The application uses pretrained model inference and external Gemini inference. It does not train BART, the sentiment model, or the Sentence Transformer from scratch, and it does not fine-tune them as part of the documented workflow. Gemini is called as an external model; SupportIQ does not train or fine-tune it. The priority engine is hand-authored deterministic logic, not a machine-learned model.

**Data used for development and evaluation:** The reported classification and priority evaluations use synthetic labelled ticket datasets. Sentiment uses 30 labelled synthetic examples, plus 507 real tickets without human sentiment labels and a six-ticket manual spot check. Summarization uses 13 synthetic cases; knowledge-base retrieval uses six manually reviewed synthetic queries plus a separate historical seven-query experiment; team recommendation uses nine synthetic cases. These are evaluation samples, not model-training datasets. The available evidence does not establish a train/validation/test split for fine-tuning because no fine-tuning was performed. Do not describe these evaluation datasets as training data.

### 5.5 Prompt design and generative-output validation

Gemini is used for category analysis, priority-signal extraction, summarization, and team recommendation. The application prompts provide task-specific ticket context and constrain the requested response:

- **Category analysis:** asks the model to identify the most appropriate supported category and relevant secondary categories from the supplied category set.
- **Priority signal extraction:** asks for the five defined signal fields (security, scope, severity, business impact, and workaround), with allowed values and evidence-conscious instructions. It is not asked to make the final priority decision.
- **Summarization:** asks for a concise summary grounded in the supplied ticket facts and available issue context.
- **Team recommendation:** supplies ticket/category context and configured team responsibilities, and requests a structured primary/additional team recommendation with explanation/evidence.

The backend does not treat generated text as trusted business logic. Where structured fields are required, responses are parsed and validated. Priority signals must use the defined fields and allowed values before they are passed to the deterministic engine. Team recommendations are checked against allowed team names, expected structure, primary-team constraints, duplicate prevention, and required explanation/evidence fields. Human confirmation remains available for category and priority decisions.

This is a description of the prompt design and validation approach, not a verbatim reproduction of every production prompt. The exact prompt templates remain in the relevant AI-engine source modules.

### 5.6 External API reliability, latency, and cost considerations

Gemini is an external runtime dependency. Requests can fail because of service availability, network conditions, quota/rate limits, or invalid credentials. The ticket-processing service isolates analysis stages and records warnings so an unavailable AI stage can result in partial analysis where supported; database persistence failure remains a request failure.

The evaluation runs observed transient HTTP 503 responses. The affected priority-extraction records were retried successfully, and all 120 final records completed. The measured average Gemini call latency was 1.2223 seconds for the 120 priority-signal extraction records and 1.3172 seconds for the 120-ticket category evaluation. These are measured averages for those evaluation runs, not service-level guarantees or end-to-end ticket latency.

The project evidence does not include a verified token-usage or billing export, so no monetary cost figure is claimed. Production operation should monitor request count, prompt/output token usage, latency percentiles, retries, rate-limit responses, and provider charges. Rate limits and quotas are provider/account dependent; the application should be configured and load-tested against the limits of the deployed Gemini account rather than assuming unlimited throughput.

### 5.7 Evaluation methodology

AI/ML evaluation is documented separately in [Testing and Evaluation Report](TESTING_AND_EVALUATION_REPORT.md). The recorded evidence includes:
- a 120-ticket synthetic category comparison between BART and Gemini;
- a 30-example labelled synthetic sentiment comparison, plus an unlabelled real-ticket comparison and a small manual spot check;
- 120 completed priority-signal extraction predictions and per-signal/exact-match metrics;
- a 120-ticket evaluation of the deterministic priority engine;
- a 13-case manual summarization review;
- a six-query production knowledge-base retrieval review and a separate historical retrieval experiment; and
- a nine-case team-recommendation review.

The report distinguishes software/API tests from model-quality evaluation. The recorded 70 backend tests and 74 API tests (144 total) verify tested software behaviour; they are not model accuracy scores.

### 5.8 Known AI/ML limitations and assumptions

- Synthetic evaluation sets are small and may not represent real support-ticket distributions.
- Expected labels may be ambiguous or inconsistent with ticket narratives; measured accuracy depends on label quality.
- Real-ticket sentiment comparison without human labels measures model agreement, not accuracy.
- Gemini depends on external service availability, network connectivity, rate limits, and valid credentials. Transient errors have occurred and retry behaviour is used in evaluation workflows.
- Priority-signal extraction varies by field; scope and severity were weaker than workaround and business-impact extraction in the recorded 120-case evaluation.
- The deterministic priority engine is conservative and may return Review frequently. Its evaluation showed limited accuracy and requires further rule/data review.
- The summarization sample found factual consistency in its reviewed cases but did not satisfy the requested 2–3 sentence format.
- The retrieval threshold can send relevant but below-threshold results to manual review; ranking may place a relevant result below a less-specific result.
- Team recommendations can include speculative additional teams; human review remains necessary.
- Model outputs are decision support. Operators remain responsible for confirming categories, impact signals, priorities, and routing decisions.

---

## 6. Backend architecture

### 6.1 Application structure

The backend follows a layered structure:

- **API layer — `backend/app/api/`:** FastAPI route modules and central router registration.
- **Schema layer — `backend/app/schemas/`:** Pydantic request schemas and validation.
- **Service layer — `backend/app/services/`:** Application orchestration, including `ticket_service.py`.
- **Database/repository access:** PostgreSQL connection utilities and parameterized SQL operations.
- **AI engine — `ai_engine/`:** Reusable model inference, retrieval, rule logic, and recommendation modules.

The FastAPI application is created in `backend/app/main.py`. It configures CORS for the local React origin, includes the API router, and exposes `/` and `/health`.

### 6.2 API organisation

The central router registers route groups under the `/api` prefix.

| Route group | Main endpoint(s) | Responsibility |
|---|---|---|
| Ticket management | `POST /api/tickets`, `GET /api/tickets`, `GET /api/tickets/{ticket_id}` | Create, list, and retrieve tickets. |
| Ticket workflow | `PATCH /api/tickets/{ticket_id}/status`, `POST /api/tickets/{ticket_id}/accepted-resolutions` | Update lifecycle status and record accepted resolutions. |
| Classification review | `POST /api/tickets/{ticket_id}/confirm-classification` | Save human-confirmed categories and generate a fresh team recommendation from confirmed categories. |
| Priority review | `POST /api/tickets/{ticket_id}/confirm-priority` | Validate confirmed signals, recalculate priority, and persist the result. |
| Ticket analysis | `POST /api/classify-category` (registered by the analysis route group) | Run category analysis. |
| Sentiment | `POST /api/sentiment` (registered by the sentiment route group) | Run sentiment inference. |
| Priority analysis | `POST /api/priority` (registered by the priority route group) | Extract/assess priority signals and priority. |
| Summarization | `POST /api/summarize-ticket` | Generate a ticket summary. |
| Knowledge base | `POST /api/knowledge-base/recommend` | Retrieve similar knowledge-base issues. |
| Bulk upload | `POST /api/tickets/bulk-upload`, `GET /api/tickets/batches`, `GET /api/tickets/batches/{batch_id}`, `GET /api/tickets/batches/{batch_id}/export` | Upload, inspect, and export CSV batches. |
| Recommendation feedback | `/api` recommendation-feedback route group | Record feedback on recommendations. |
| Service status | `GET /`, `GET /health` | Basic service and health responses. |

The exact request and response schemas are defined in the corresponding route modules and Pydantic schemas. FastAPI's generated OpenAPI documentation can be used to inspect the live API contract when the backend is running.

### 6.3 Ticket request-response flow

1. FastAPI receives the HTTP request.
2. Pydantic validates the payload.
3. The route calls the ticket service.
4. The service invokes AI-engine functions and gathers their outputs.
5. Stage-specific exceptions are logged and converted into warning messages where partial processing is allowed.
6. The service writes the ticket and analysis values using PostgreSQL.
7. The API returns a JSON response containing success information, ticket fields, analysis sections, and warnings.

The service uses parameterized SQL statements. JSON-like fields are stored using PostgreSQL JSONB adaptation. Ticket insertion returns the database ID, ticket ID, status, and timestamps.

### 6.4 Database design

The primary persisted entities used by the application include:

| Table | Purpose | Main data |
|---|---|---|
| `submitted_tickets` | Central ticket and analysis record | Ticket ID/title/description, customer fields, lifecycle and analysis status, BART/Gemini/confirmed categories, priority signals and confirmed signals, priority, sentiment, summary, team recommendation, similar tickets, accepted resolutions, source/batch metadata, timestamps. |
| `knowledge_base` | Knowledge-base issue and variation records | Canonical issue information, query variations, and vector embeddings used for similarity retrieval. |
| `upload_batches` | CSV upload tracking | Batch ID, source filename, total/successful/failed/skipped row counts, batch status, upload/completion timestamps. |
| `classification_confirmations` | Human category-review history | Original description, model category outputs, confirmed primary/secondary categories, and creation timestamp. |
| `recommendation_feedback` | Recommendation feedback | Feedback associated with a recommendation/ticket workflow. |

The ticket record also maintains references to its upload batch and classification confirmation where applicable. JSONB is used for nested outputs such as category lists, priority signals, team recommendations, similar-ticket results, and accepted resolutions. The knowledge-base embeddings are queried using pgvector.

*This is a logical data model summary of the application tables and fields used by the service layer; consult the database initialization/migration SQL for the authoritative physical schema and constraints.*

### 6.5 Error handling

- Invalid request payloads are rejected by Pydantic/FastAPI validation.
- Invalid category, priority, CSV structure, or top-k values are rejected with client errors.
- Ticket analysis stages are independently guarded in the ticket service. Failures are logged and appended to the response warnings; analysis status becomes `partial` when warnings exist.
- Database insertion failures are logged and returned as HTTP 500 with a generic ticket-save error.
- Ticket and batch lookups return HTTP 404 when the requested record does not exist.
- CSV upload enforces a 5 MB limit, a maximum of 100 rows, UTF-8 decoding, required columns, and duplicate checks.
- External Gemini service errors can be transient. The application reports recommendation availability separately where applicable and does not discard a successfully saved human category confirmation merely because a subsequent team recommendation fails.

---

## 7. Frontend architecture

### 7.1 Technology and organisation

The frontend is a React 19 application built and served with Vite 7. The repository describes the UI as feature-organised, with ticket, analysis, similar-ticket, bulk-upload, and dashboard areas. Recharts is included for chart-based dashboard visualisation.

The frontend is responsible for:
- collecting and validating operator input before submission;
- calling FastAPI endpoints over HTTP;
- displaying ticket details and AI-generated analysis;
- presenting model suggestions and human confirmation controls;
- showing similar knowledge-base issues and team recommendations;
- managing CSV upload history, batch details, and export actions; and
- presenting ticket status and accepted-resolution workflows.

### 7.2 Major screens and components

| Screen/feature | Purpose |
|---|---|
| Dashboard | Presents an overview of ticket activity and analytical summaries using frontend visualisations. |
| Tickets | Lists submitted tickets and provides access to ticket details and analysis. |
| Ticket detail / analysis | Displays category predictions, priority and signals, sentiment, summary, similar tickets, team recommendation, and review actions. |
| Bulk upload | Accepts CSV uploads and displays processing results. |
| Upload history / batch detail | Shows batch-level status and associated ticket rows; supports opening a ticket and exporting the batch. |
| Similar tickets / knowledge-base area | Presents related knowledge-base results and recommendation information. |

### 7.3 Frontend-to-backend communication

- The frontend calls the FastAPI backend at the configured API base URL; the local backend is served at `http://127.0.0.1:8000`.
- During local development, Vite serves the React application at `http://localhost:5173`.
- FastAPI CORS currently allows `http://localhost:5173`.
- JSON requests are used for ticket operations and analysis endpoints.
- Multipart form upload is used for CSV bulk upload.
- CSV export is returned by the backend as a downloadable response.

### 7.4 Navigation and state

The application uses feature-oriented screens and navigation for ticket management and bulk-upload workflows. The bulk-upload flow retains the selected batch context when opening a ticket from a batch so the operator can return to the same batch view. Frontend state is used to coordinate the current screen, selected batch, selected ticket, and navigation return point.

*Exact component names and screen composition can evolve independently of this architecture summary; the frontend source code is the implementation reference.*

---

## 8. Deployment and execution

### 8.1 Runtime prerequisites

The recorded development environment uses:
- Windows with PowerShell for the documented local workflow;
- Python 3.12.3;
- Node.js 20.19.6;
- Git 2.51.0;
- PostgreSQL 19;
- pgvector 1.0.0; and
- access to the configured Gemini API.

Package versions recorded during project development include FastAPI 0.166.0, React 19, Vite 7, and `google-genai` 3.9.0. Use the repository's dependency files as the authoritative installation source.

### 8.2 Configuration

Create a local environment file from the project's example configuration if present. Configure, at minimum:
- PostgreSQL host, port, database name, username, and password or the connection setting expected by the database connection module;
- Gemini API credentials;
- the Gemini model setting (the project uses `GEMINI_MODEL_NAME`, defaulting to `gemini-3.5-flash-lite`); and
- any model/cache or application settings required by the installed project configuration.

Do not commit `.env`, API keys, database passwords, customer data, or other secrets. Exact environment variable names should be taken from the current environment example/configuration and database connection implementation rather than guessed.

### 8.3 Database setup

1. Install and start PostgreSQL.
2. Install/enable the pgvector extension in the target database.
3. Apply the repository's database initialization and migration scripts in the documented order.
4. Ensure the application database contains the required application tables and the populated knowledge-base records.
5. Configure the backend's database connection settings.
6. Verify database connectivity before starting ticket processing.

The knowledge-base retrieval workflow depends on the stored query variations and embeddings. A database with only empty tables is not sufficient for equivalent retrieval behaviour.

### 8.4 Backend execution

From the repository root, activate the Python virtual environment, install the backend dependencies from the project's dependency file, and start the FastAPI application using the configured ASGI entry point.

The application module is `backend.app.main:app`. The development server is commonly started with:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify:
- root endpoint: `http://127.0.0.1:8000/`
- health endpoint: `http://127.0.0.1:8000/health`
- interactive API documentation: `http://127.0.0.1:8000/docs`

### 8.5 Frontend execution

From the frontend directory:

```powershell
npm install
npm run dev
```

Vite serves the frontend at `http://localhost:5173` unless configured otherwise. Ensure the frontend API base URL points to the running backend and that the backend CORS allow-list includes the frontend origin.

For a production frontend build:

```powershell
npm run build
npm run preview
```

### 8.6 Deployment approach and operational considerations

The verified project workflow is a local development setup. A production deployment should separately define:
- a production ASGI process manager and reverse proxy;
- HTTPS and a restricted CORS allow-list;
- secure secret management and least-privilege database credentials;
- managed PostgreSQL with pgvector support, backups, and migration procedures;
- model download/cache strategy for local inference;
- Gemini rate-limit, timeout, retry, and fallback policies;
- structured logs, monitoring, and alerting;
- data retention, access control, and protection of customer information; and
- frontend/backend environment-specific configuration.

No cloud provider, production URL, container orchestration platform, or production high-availability setup is asserted by this document because those deployment details are not established by the verified implementation evidence.

---

## 9. Future improvements

### 9.1 AI/ML quality

- Build a larger, representative, human-labelled ticket dataset and independently review ambiguous labels.
- Improve scope and severity extraction with clearer definitions, stronger examples, and explicit uncertainty handling.
- Review deterministic priority rules using error analysis and independent validation data; do not tune and report performance on the same holdout set.
- Improve summarization format adherence and evaluate factual consistency with independent reviewers and reference summaries.
- Expand retrieval evaluation using a larger query set and human relevance judgements; measure Precision@k, Recall@k, MRR, and nDCG.
- Expand team recommendation evaluation and measure primary-team accuracy, top-k usefulness, unsupported recommendations, and reviewer acceptance.
- Track model versions, prompts, inference latency, retry counts, and evaluation dataset versions for reproducibility.

### 9.2 Application and backend

- Add centralized configuration validation and typed settings management.
- Standardize model timeout, retry, rate-limit, and circuit-breaker behaviour.
- Add correlation/request IDs and structured observability across API, model, and database operations.
- Add pagination/filtering and performance indexes based on observed ticket volume.
- Consider asynchronous/background processing for large uploads or slow external inference, with durable job status and retry handling.
- Strengthen database migration/version management and add explicit data-retention policies.

### 9.3 Frontend and operator workflow

- Improve visibility of model confidence, evidence, and uncertainty without implying that a score guarantees correctness.
- Make partial-analysis warnings and unavailable model stages clear to operators.
- Improve keyboard accessibility, responsive layouts, and validation feedback.
- Add clear audit history for human category and priority changes.
- Improve batch progress reporting for larger uploads.

### 9.4 Scalability and security

- Separate API and inference workloads if concurrency increases.
- Use controlled worker pools or task queues for expensive model calls.
- Cache reusable embeddings and avoid unnecessary repeated inference where safe.
- Monitor database connection usage and vector-search latency as the knowledge base grows.
- Add role-based access control, secure authentication, audit logging, encrypted transport, and managed secret storage before exposing the system beyond a trusted development environment.
- Establish load, resilience, and recovery tests before production rollout.

---

## Appendix A — Related project documentation

- [Testing and Evaluation Report](TESTING_AND_EVALUATION_REPORT.md) — AI/ML component evaluation, metrics, limitations, and software test evidence.
- [Project repository](https://github.com/mayuri-gaikwad5/Support-Ticket-Intelligence) — implementation source and supporting project artefacts.

## Appendix B — Document accuracy note

This document describes the implementation and test evidence available in the repository at the time of writing. Where a physical schema detail, environment variable name, or production deployment setting is not established by the inspected source, it is intentionally described at the logical/configuration level rather than invented. Keep this document synchronized with code changes and database migrations.
