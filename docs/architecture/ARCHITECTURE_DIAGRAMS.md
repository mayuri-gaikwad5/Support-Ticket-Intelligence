# SupportIQ — Architecture Diagrams

This document is the canonical diagram reference for the current repository implementation. The diagrams are based on the registered FastAPI routes, ticket service orchestration, AI-engine modules, and SQL usage inspected in the source tree.

> **Architecture boundary:** The React frontend and FastAPI backend are application components. The AI engine is a set of Python modules called by the backend; it is not represented as a separately deployed microservice. Gemini is an external API. BART, MiniLM, and the sentiment transformer are model runtimes loaded by the Python application. PostgreSQL with pgvector is the persistent database and vector-search engine.

## 1. System context and logical architecture

This view shows the runtime boundary and the principal responsibilities. It intentionally avoids implying that internal Python modules communicate over HTTP.

```mermaid
flowchart LR
    USER["Support agent"]
    subgraph CLIENT["Client"]
        UI["React 19 + Vite UI"]
    end
    subgraph APP["Python application runtime"]
        API["FastAPI application<br/>REST routes + validation"]
        SVC["Ticket service<br/>orchestration + persistence"]
        subgraph AI["AI engine modules"]
            PIPE["Knowledge-base analysis pipeline<br/>classification + retrieval + provisional routing"]
            CLS["Classification<br/>BART + Gemini validation"]
            KB["Knowledge-base retrieval<br/>MiniLM embeddings"]
            TEAM["Team recommendation<br/>Gemini"]
            PRI["Priority analysis<br/>Gemini signals + Python rules"]
            SEN["Sentiment analysis<br/>Horizon Labs transformer"]
            SUM["Ticket summarization<br/>Gemini"]
        end
        DBACCESS["Database connection layer<br/>psycopg"]
    end
    subgraph EXTERNAL["External / persistent services"]
        GEM["Google Gemini API"]
        PG[("PostgreSQL<br/>pgvector extension")]
    end

    USER --> UI
    UI <-->|"HTTP / JSON"| API
    API --> SVC
    SVC --> PIPE
    SVC --> PRI
    SVC --> SEN
    SVC --> SUM
    SVC --> DBACCESS
    PIPE --> CLS
    PIPE --> KB
    PIPE --> TEAM
    CLS -->|"zero-shot inference"| BART["BART-large-MNLI<br/>local model runtime"]
    CLS -->|"classification validation"| GEM
    KB -->|"encode query"| MINILM["all-MiniLM-L6-v2<br/>local embedding runtime"]
    KB <-->|"vector query / KB rows"| DBACCESS
    PRI -->|"extract impact signals"| GEM
    SUM -->|"generate summary"| GEM
    TEAM -->|"generate team routing"| GEM
    DBACCESS <-->|"SQL"| PG

    classDef user fill:#eef2ff,stroke:#64748b,color:#0f172a
    classDef client fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    classDef app fill:#ecfdf5,stroke:#059669,color:#064e3b
    classDef model fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef storage fill:#f3e8ff,stroke:#9333ea,color:#581c87
    class USER user
    class UI client
    class API,SVC,PIPE,CLS,KB,PRI,SEN,SUM,TEAM,DBACCESS app
    class BART,MINILM,GEM model
    class PG storage
```

**Reading the diagram:** The browser calls FastAPI endpoints. The ticket service orchestrates the analysis modules for a submitted ticket. Those modules call local transformer models and/or the external Gemini API as indicated. The knowledge-base retriever and ticket service use the database connection layer to read or write PostgreSQL data.

## 2. Single-ticket submission and processing sequence

The sequence reflects `POST /api/tickets` and `backend/app/services/ticket_service.py::process_ticket`. The service runs the analysis stages with independent exception handling, then attempts one persistence operation. A stage failure creates a warning and can result in a partial analysis; a failed final database insert means the ticket is not reported as saved.

```mermaid
sequenceDiagram
    autonumber
    actor Agent as Support agent
    participant UI as React frontend
    participant API as FastAPI tickets route
    participant SVC as ticket_service.process_ticket
    participant PIPE as KB/classification pipeline
    participant MODELS as BART, MiniLM and Gemini
    participant TEAM as Team recommender
    participant PRI as Priority modules
    participant SEN as Sentiment model
    participant SUM as Summary module
    participant DBACCESS as Database connection layer
    participant DB as PostgreSQL

    Agent->>UI: Enter ticket details
    UI->>API: POST /api/tickets
    API->>SVC: process_ticket(validated request)
    SVC->>PIPE: Analyze description
    PIPE->>MODELS: BART scope/category + Gemini classification
    opt Gemini classification is classified
        PIPE->>TEAM: Recommend teams from Gemini categories and issues
        TEAM->>MODELS: Generate provisional routing
        MODELS-->>TEAM: Validated team recommendation
        TEAM-->>PIPE: Provisional team recommendation
    end
    PIPE->>MODELS: MiniLM query embedding
    PIPE->>DBACCESS: Retrieve ranked KB candidates
    DBACCESS->>DB: Execute pgvector query
    DB-->>DBACCESS: Candidate issues and resolution context
    DBACCESS-->>PIPE: Ranked KB candidates
    PIPE-->>SVC: Classification, KB results, team recommendation

    SVC->>PRI: Extract priority signals
    PRI->>MODELS: Gemini structured signal extraction
    MODELS-->>PRI: Validated impact signals
    PRI->>PRI: Apply deterministic priority rules
    PRI-->>SVC: Priority result and signals

    SVC->>SEN: Analyze sentiment
    SEN-->>SVC: Sentiment label and score
    SVC->>SUM: Summarize ticket and analysis context
    SUM->>MODELS: Gemini summary generation
    MODELS-->>SUM: Summary
    SUM-->>SVC: Summary result

    Note over SVC: Analysis stages are isolated. A stage failure adds a warning and later stages continue.
    SVC->>DBACCESS: Insert submitted ticket and available analysis
    DBACCESS->>DB: Execute INSERT into submitted_tickets
    alt Insert succeeds
        DB-->>DBACCESS: Saved ticket identifiers and timestamps
        DBACCESS-->>SVC: Saved ticket identifiers and timestamps
        SVC-->>API: Ticket + analysis + warnings
        API-->>UI: HTTP 201 response
        UI-->>Agent: Display saved ticket and analysis
    else Insert fails
        DB-->>DBACCESS: Database error
        DBACCESS-->>SVC: Database error
        SVC-->>API: HTTP 500 error
        API-->>UI: Submission failure
        UI-->>Agent: Show that ticket could not be saved
    end
```

**Bulk CSV note:** `POST /api/tickets/bulk-upload` validates the CSV and processes rows sequentially. Each accepted row is passed to the same `process_ticket` service with CSV batch metadata. The route records per-row success, failure, or duplicate-skip results and updates the upload-batch summary.

## 3. Classification, retrieval, and human confirmation

The pipeline runs BART and Gemini classification, then attempts a provisional team recommendation whenever Gemini returns a classified result. It returns immediately without KB retrieval only when both models identify the ticket as out-of-scope, or when BART says the ticket is out-of-scope (in which case manual review is returned if the models do not both agree it is out-of-scope). If BART says the ticket is in-scope, KB retrieval proceeds even when Gemini is unavailable, requests review, or disagrees with BART; the classification status remains available for the human reviewer. The initial team recommendation is provisional; the ticket confirmation endpoint generates it again using the human-confirmed categories.

```mermaid
flowchart TD
    A["Ticket description"] --> B["BART scope and category prediction"]
    B --> C["Gemini structured classification"]
    C --> D{ "Gemini classified?" }
    D -->|Yes| E["Generate provisional team recommendation"]
    D -->|No| F["No provisional team recommendation"]
    E --> G["Combine BART and Gemini outcomes"]
    F --> G
    G --> H{ "Both models out of scope?" }
    H -->|Yes| I["out_of_scope<br/>stop KB retrieval"]
    H -->|No| J{ "BART says in-scope?" }
    J -->|No| K["manual_review<br/>stop KB retrieval"]
    J -->|Yes| L["Retrieve KB candidates<br/>MiniLM + pgvector"]
    L --> M{ "Any candidates?" }
    M -->|No| N["no_candidates"]
    M -->|Yes| O{ "Top similarity >= 0.70?" }
    O -->|Yes| P["candidate_match<br/>human verification required"]
    O -->|No| Q["manual_review<br/>weak similarity"]
    I --> R["Human reviews ticket if needed"]
    K --> R
    N --> R
    P --> R
    Q --> R
    R --> S["Human confirms primary and secondary categories"]
    S --> T["Save classification confirmation"]
    T --> U["Update submitted ticket"]
    U --> V["Regenerate team recommendation<br/>using confirmed categories"]
    V --> W["Persist confirmed categories and team result"]
```

**Important distinction:** A matched BART/Gemini category does not mean the human-confirmation endpoint has been called. The application stores the model outputs and classification status separately from a later human confirmation. Team recommendations generated before confirmation are provisional.

## 4. Knowledge-base semantic retrieval

The runtime retriever encodes the incoming description with `sentence-transformers/all-MiniLM-L6-v2`, then queries the `knowledge_base` table using pgvector cosine distance. Query variations are grouped by canonical `issue_id`; only the best-matching variation for each issue is retained. The pipeline uses the top result and a code-level threshold of 0.70 to decide whether it can present a candidate match or require manual review.

```mermaid
flowchart TD
    A["Incoming ticket description"] --> B["MiniLM sentence encoder<br/>384-dimensional normalized vector"]
    B --> C["PostgreSQL knowledge_base table"]
    C --> D["pgvector cosine-distance search"]
    D --> E["Rank query variations per issue_id"]
    E --> F["Keep highest-ranked variation per canonical issue"]
    F --> G["Sort by similarity and return top_k (default 5)"]
    G --> K{ "Any candidates returned?" }
    K -->|No| L["no_candidates"]
    K -->|Yes| H{ "Top similarity score >= 0.70?" }
    H -->|Yes| I["candidate_match<br/>candidate only; human verification required"]
    H -->|No| J["manual_review<br/>no sufficiently strong candidate"]
    I --> M["Human inspects symptoms, diagnostics and resolution"]
    J --> M
    L --> M
    M --> N["Accept applicable resolution explicitly"]
    N --> O["Save accepted resolution on submitted ticket"]
```

The similarity score is a vector-similarity measure, not a calibrated probability or proof of identical root cause. A candidate match must not be treated as an automatically approved resolution.

## 5. Priority analysis and human correction

```mermaid
flowchart TD
    A["Ticket description"] --> B["Gemini extracts structured impact evidence"]
    B --> C["Validate signal names and allowed values"]
    C --> D{ "Signals usable?" }
    D -->|No / unavailable| E["Unavailable or review state"]
    D -->|Yes| F["Python deterministic priority engine"]
    F --> G["Use security, scope, severity,<br/>business impact, workaround and category"]
    G --> H{ "Evidence sufficient and consistent?" }
    H -->|Yes| I["Critical / High / Medium / Low"]
    H -->|No| E
    E --> J["Human reviews or corrects signals"]
    I --> K["Persist priority and extracted signals"]
    J --> L["Confirm corrected signals"]
    L --> M["Recalculate with same deterministic rules"]
    M --> K
```

Sentiment is deliberately not an input to the priority engine. The priority engine receives structured impact signals and category context; it does not infer priority from a negative tone.

## 6. Logical persistence model

The diagram below separates the principal data sets used by the application. It shows application-level references and data ownership, **not verified foreign-key constraints**. The repository contains explicit migrations for `classification_confirmations` and `recommendation_feedback`; the inspected ticket and upload routes also reference `submitted_tickets` and `upload_batches`, while the Knowledge Base migration script creates `knowledge_base`. A complete checked-in DDL definition for every table was not present in the inspected repository. Therefore, column lists below are limited to fields directly observed in application SQL.

```mermaid
erDiagram
    SUBMITTED_TICKETS {
        bigint id PK
        string ticket_id
        string ticket_title
        text ticket_description
        string customer_name
        string customer_email
        string ticket_status
        string analysis_status
        string bart_primary_category
        string gemini_primary_category
        jsonb gemini_secondary_categories
        string confirmed_primary_category
        jsonb confirmed_secondary_categories
        string classification_status
        bigint confirmation_id "application-level reference"
        string priority
        jsonb priority_signals
        jsonb confirmed_priority_signals
        string priority_status
        string sentiment
        float sentiment_score
        text ticket_summary
        jsonb team_recommendation
        jsonb similar_tickets
        jsonb accepted_resolutions
        string submission_source
        string upload_batch_id "application-level reference"
        int source_row_number
        timestamp created_at
        timestamp updated_at
    }

    CLASSIFICATION_CONFIRMATIONS {
        bigint id PK
        text ticket_description
        string bart_primary_category
        string gemini_primary_category
        jsonb gemini_secondary_categories
        jsonb identified_issues
        string confirmed_primary_category
        jsonb confirmed_secondary_categories
        timestamp created_at
    }

    KNOWLEDGE_BASE {
        bigint id PK
        string issue_id
        string issue_title
        string category
        string application
        text query_text
        string query_type
        text symptoms
        text possible_causes
        text diagnostic_steps
        text resolution_steps
        text escalation_conditions
        string verification_status
        vector embedding
    }

    RECOMMENDATION_FEEDBACK {
        bigint id PK
        string issue_id
        text ticket_description
        string decision
        float similarity_score
        timestamp created_at
    }

    UPLOAD_BATCHES {
        string batch_id
        string original_filename
        int total_rows
        int successful_rows
        int failed_rows
        int skipped_rows
        string batch_status
        timestamp uploaded_at
        timestamp completed_at
    }

    SUBMITTED_TICKETS }o..o| CLASSIFICATION_CONFIRMATIONS : "confirmation_id (app-level)"
    SUBMITTED_TICKETS }o..o| UPLOAD_BATCHES : "upload_batch_id (app-level)"
    KNOWLEDGE_BASE ||..o{ RECOMMENDATION_FEEDBACK : "issue_id (feedback context)"
```

**Schema caveat:** The dotted connectors represent application-level associations inferred from route queries and payloads. They do not assert database-enforced foreign keys. The exact DDL, primary-key/unique constraints, indexes, nullability, and cascade behavior for `submitted_tickets` and `upload_batches` must be verified against the target database before treating this as a physical ERD. The `knowledge_base` table is created by `ai_engine/knowledge_base/migrate.py`; the feedback table has a checked-in SQL migration.

## 7. API routing overview

```mermaid
flowchart TB
    APP["FastAPI app<br/>backend/app/main.py"] --> ROUTER["api_router<br/>backend/app/api/router.py"]
    ROUTER --> A["analysis.py<br/>/api/classify-category"]
    ROUTER --> S["sentiment.py<br/>/api/analyze-sentiment"]
    ROUTER --> P["priority.py<br/>/api/analyze-priority"]
    ROUTER --> K["knowledge_base.py<br/>/api/knowledge-base/recommend"]
    ROUTER --> F["recommendation_feedback.py<br/>/api/knowledge-base/feedback"]
    ROUTER --> C["classification_confirmation.py<br/>/api/classification/confirm"]
    ROUTER --> Z["summarization.py<br/>/api/summarize-ticket"]
    ROUTER --> B["bulk_upload.py<br/>/api/tickets/bulk-upload + batch routes"]
    ROUTER --> T["tickets.py<br/>/api/tickets + ticket actions"]
    T --> TS["ticket_service.py<br/>submission orchestration"]
    B --> TS
    TS --> AI["AI engine modules"]
    TS --> DB[("PostgreSQL")]
    K --> AI
    F --> DB
    C --> AI
    C --> DB
```

## 8. Diagram conventions and maintenance

- Solid arrows represent runtime calls or data flow observed in the code.
- The application runtime is a logical boundary, not a container or microservice deployment claim.
- External Gemini calls are distinct from local model inference.
- Database associations shown with dotted connectors are application-level references unless verified by DDL.
- Archived experiments and empty legacy modules are not shown as active runtime components.
- When routes, service orchestration, model selection, database fields, or persistence behavior change, update the corresponding diagram and its explanatory text in the same change.
