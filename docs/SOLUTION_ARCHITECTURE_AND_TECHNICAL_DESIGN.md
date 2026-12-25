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
2. Run category analysis using BART and Gemini through the knowledge-base analysis pipeline. When Gemini classification is available, generate an initial team recommendation using the ticket context and configured team responsibilities.
3. Retrieve similar knowledge-base issues using sentence embeddings and pgvector when the ticket is eligible for retrieval.
4. Ask Gemini to extract five priority-impact signals.
5. Apply deterministic business rules to assign a priority or request review.
6. Analyse sentiment using the configured sentiment model.
7. Generate a concise ticket summary using Gemini.
8. Persist the ticket and available analysis results in PostgreSQL.
9. Return the saved ticket, analysis results, and any warnings to the frontend.

If a Support Team member or Supervisor later confirms the ticket categories, the backend generates a fresh team recommendation using the confirmed categories.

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

The table distinguishes the versions recorded for the development environment from the versions declared or locked by the project manifests. Backend `requirements.txt` uses minimum-version constraints for most packages; the frontend lockfile records the resolved package versions.

| Layer | Technology | Version / configuration | Purpose |
|---|---|---|---|
| Programming language | Python | 3.12.3 (development environment) | Backend APIs, AI/ML orchestration, data processing and evaluation scripts. |
| Frontend framework | React | 19.3.1 (lockfile) | Component-based user interface for ticket operations and analysis views. |
| Frontend rendering | React DOM | 19.3.1 (lockfile) | Renders the React application in the browser. |
| Frontend tooling | Vite | 7.3.8 (lockfile) | Frontend development server and production build tooling. |
| Frontend charting | Recharts | 3.11.3 (lockfile) | Dashboard charts and data visualisation. |
| Backend framework | FastAPI | 0.166.0 (recorded environment) | Typed HTTP API, route modularity and API documentation support. |
| ASGI server | Uvicorn | `uvicorn[standard]` declared in requirements | Runs the FastAPI application as an ASGI service. |
| API/schema validation | Pydantic | Used through FastAPI and application schemas | Validates ticket submissions and other request payloads. |
| Database | PostgreSQL | 19 (recorded development environment) | Persistent relational storage for tickets, batches, confirmations, feedback and knowledge-base records. |
| Vector extension | pgvector | 1.0.0 (recorded environment); requirements declare `pgvector>=0.3` | Stores and queries embedding vectors within PostgreSQL. |
| Python database driver | Psycopg | `psycopg[binary]>=3.2` declared in requirements | PostgreSQL connectivity, parameterized queries, row mapping and JSONB handling. |
| Hybrid retrieval | Dense retrieval, BM25 and Reciprocal Rank Fusion | `rank-bm25==0.2.2`; pgvector for dense similarity | Combines semantic and lexical candidate rankings; Dense similarity remains a separate evidence threshold for resolution guidance. |
| LLM service | Google Gemini via `google-genai` | Default configured model: `gemini-3.5-flash-lite` | Contextual category analysis, priority-signal extraction, summarization and team recommendation. |
| Zero-shot classification | Hugging Face Transformers; `facebook/bart-large-mnli` | Model identifier configured in the application | BART-based ticket category prediction and comparison with Gemini classification. |
| Sentiment analysis | `Horizon-Labs/multilingual-sentiment-small` | Configured production model | Positive, neutral and negative sentiment analysis. |
| Embeddings | Sentence Transformers; `sentence-transformers/all-MiniLM-L6-v2` | Configured embedding model | Converts ticket and knowledge-base text into normalized 384-dimensional vectors for similarity retrieval. |
| NLP preprocessing | spaCy | `spacy>=3.7,<4.0`; `en_core_web_sm` model | Sentence/clause segmentation used by the sentiment-analysis workflow. |
| ML runtime | PyTorch | `torch>=2.2` declared in requirements | Runtime dependency for transformer-based machine-learning models. |
| Testing | pytest and HTTPX | `pytest>=7.4`; `httpx>=0.27` | Unit, integration and API testing. |
| Version control | Git and GitHub | — | Source control, collaboration and technical documentation storage. |

**Version note:** Exact frontend versions above are taken from `frontend/package-lock.json`. Backend package constraints are taken from the root `requirements.txt`; the recorded Python, FastAPI, PostgreSQL and pgvector versions describe the development environment and are not all pinned by that manifest. SQLAlchemy appears in the dependency manifest, but it is not listed as an application technology here because its active use in the current application code has not been established.

### 3.1 Stack selection rationale

- **FastAPI + Pydantic** provide a clear boundary between HTTP input validation and application logic.
- **React + Vite** support a modular single-page frontend and a straightforward development/build workflow.
- **PostgreSQL + pgvector** provide persistent relational storage and vector similarity retrieval without a separate vector database.
- **Gemini** handles language tasks requiring contextual interpretation and structured generation.
- **BART** provides an independent classification model for comparison rather than making category analysis dependent on a single model.
- **Sentence Transformers + BM25 + Reciprocal Rank Fusion** combine semantic and lexical retrieval signals for knowledge-base discovery.
- **A deterministic priority engine** keeps final priority assignment rule-based and auditable after Gemini extracts the input signals. Sentiment is intentionally excluded from priority assignment.
---

## 4. System architecture

### 4.1 High-level architecture

The architecture is shown from left to right to make the system boundaries and request flow clear. Each column represents a logical layer, from the support operator and browser interface through the backend and AI/ML processing to persistent storage. Gemini is shown separately because it is an external inference service; it is not hosted inside the SupportIQ backend.

**Diagram 1 — SupportIQ Overall System Architecture**

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "background": "#F3F6FC",
    "fontFamily": "Arial",
    "fontSize": "25px",
    "lineColor": "#53677D",
    "textColor": "#172B4D"
  },
  "flowchart": {
    "htmlLabels": true,
    "nodeSpacing": 35,
    "rankSpacing": 55,
    "padding": 35,
    "curve": "linear",
    "useMaxWidth": true
  }
}}%%

flowchart LR

    subgraph USERS["USER ROLES"]
        direction TB
        CLIENT["CLIENT"]
        SUPPORT["SUPPORT TEAM"]
        SUPERVISOR["SUPERVISOR"]
    end

    subgraph FRONTEND["PRESENTATION LAYER — REACT 19 + VITE"]
        direction TB
        UI["SUPPORTIQ WEB APPLICATION"]
        TS["Ticket Submission"]
        TM["Ticket Management"]
        HR["Review Screens"]
        BU["CSV Bulk Upload"]
        DBR["Dashboard & Analytics"]
        UI --> TS
        UI --> TM
        UI --> HR
        UI --> BU
        UI --> DBR
    end

    subgraph BACKEND["APPLICATION LAYER — FASTAPI"]
        direction TB
        ROUTER["Central API Router"]
        AUTH["Authentication & RBAC"]
        TICKET["Ticket Management Routes"]
        ANALYSIS["AI Analysis Routes"]
        BATCH["Bulk Upload Routes"]
        SERVICE["Ticket Processing Service"]
        WORKFLOW["Confirmation & Resolution Workflows"]
        ROUTER --> AUTH
        AUTH --> TICKET
        AUTH --> ANALYSIS
        AUTH --> BATCH
        TICKET --> SERVICE
        ANALYSIS --> SERVICE
        BATCH --> SERVICE
        SERVICE --> WORKFLOW
    end

    subgraph AI["AI / ML INTELLIGENCE LAYER"]
        direction TB
        subgraph CLASS["CLASSIFICATION & TEAM"]
            direction TB
            BART["BART Classifier"]
            GEMCLASS["Gemini Classification"]
            COMPARE["Classification Comparison"]
            TEAM["Gemini Team Recommendation"]
            BART --> COMPARE
            GEMCLASS --> COMPARE
            COMPARE --> TEAM
        end
        subgraph PRIORITY["PRIORITY ASSESSMENT"]
            direction TB
            SIGNALS["Gemini Impact Signal Extraction"]
            RULES["Python Deterministic Priority Engine"]
            SIGNALS --> RULES
        end
        SENTIMENT["Sentiment Analysis<br/>Multilingual Model + spaCy"]
        KNOWLEDGE["Hybrid Knowledge Retrieval<br/>MiniLM + BM25 + RRF"]
        SUMMARY["Gemini Ticket Summary"]
    end

    subgraph EXTERNAL["EXTERNAL / LOCAL MODEL DEPENDENCIES"]
        direction TB
        GEMINI["Google Gemini API"]
        MODELS["Local Pretrained Models<br/>BART • Sentiment • MiniLM"]
        SPACY["spaCy NLP"]
    end

    subgraph DATA["DATA LAYER — POSTGRESQL + PGVECTOR"]
        direction TB
        DB[("POSTGRESQL DATABASE")]
        USERS_DATA["Users & Role Records"]
        TICKETS_DATA["Tickets & AI Results"]
        CONFIRM["Confirmations & Feedback"]
        BATCH_DATA["Upload Batches"]
        KB["Knowledge Base & Resolutions"]
        VECTOR[("pgvector Embeddings")]
        DB --> USERS_DATA
        DB --> TICKETS_DATA
        DB --> CONFIRM
        DB --> BATCH_DATA
        DB --> KB
        KB <--> VECTOR
    end

    subgraph HUMAN["HUMAN REVIEW & CONTROL"]
        direction TB
        STAFF["SUPPORT TEAM<br/>Review & Confirmation"]
        RESOLUTION["Resolution Recording<br/>& Verification"]
        APPROVAL["SUPERVISOR<br/>Knowledge Approval / Rejection"]
        CLIENT_FEEDBACK["CLIENT<br/>Resolution Confirmation"]
        STAFF --> RESOLUTION
        RESOLUTION --> APPROVAL
        APPROVAL --> CLIENT_FEEDBACK
    end

    CLIENT --> UI
    SUPPORT --> UI
    SUPERVISOR --> UI
    TS --> ROUTER
    TM --> ROUTER
    HR --> ROUTER
    BU --> BATCH
    DBR --> TICKET
    SERVICE --> CLASS
    SERVICE --> PRIORITY
    SERVICE --> SENTIMENT
    SERVICE --> KNOWLEDGE
    SERVICE --> SUMMARY
    GEMCLASS --> GEMINI
    TEAM --> GEMINI
    SIGNALS --> GEMINI
    SUMMARY --> GEMINI
    BART --> MODELS
    SENTIMENT --> MODELS
    KNOWLEDGE --> MODELS
    SENTIMENT --> SPACY
    SERVICE <--> DB
    WORKFLOW <--> DB
    KNOWLEDGE <--> KB
    COMPARE -. "When required" .-> STAFF
    RULES -. "When required" .-> STAFF
    KNOWLEDGE -. "Recommendation review" .-> STAFF
    STAFF --> WORKFLOW
    RESOLUTION --> WORKFLOW
    APPROVAL --> WORKFLOW
    CLIENT_FEEDBACK --> WORKFLOW

    classDef user fill:#DCEBFF,stroke:#356AC3,stroke-width:3px,color:#17345B,font-size:24px;
    classDef frontend fill:#D8F0F1,stroke:#27838A,stroke-width:3px,color:#12464C,font-size:23px;
    classDef backend fill:#E1E8F8,stroke:#5269A5,stroke-width:3px,color:#26375F,font-size:23px;
    classDef ai fill:#EDE1F8,stroke:#8253AD,stroke-width:3px,color:#40255D,font-size:22px;
    classDef external fill:#FFF0D8,stroke:#C18A31,stroke-width:3px,color:#63420E,font-size:22px;
    classDef data fill:#DDF1E2,stroke:#3D8A59,stroke-width:3px,color:#1B4B2C,font-size:22px;
    classDef human fill:#F8E1E6,stroke:#B65B70,stroke-width:3px,color:#632A39,font-size:22px;
    class CLIENT,SUPPORT,SUPERVISOR user;
    class UI,TS,TM,HR,BU,DBR frontend;
    class ROUTER,AUTH,TICKET,ANALYSIS,BATCH,SERVICE,WORKFLOW backend;
    class BART,GEMCLASS,COMPARE,TEAM,SIGNALS,RULES,SENTIMENT,KNOWLEDGE,SUMMARY ai;
    class GEMINI,MODELS,SPACY external;
    class DB,USERS_DATA,TICKETS_DATA,CONFIRM,BATCH_DATA,KB,VECTOR data;
    class STAFF,RESOLUTION,APPROVAL,CLIENT_FEEDBACK human;
    style USERS fill:#EAF2FF,stroke:#356AC3,stroke-width:3px
    style FRONTEND fill:#EAF8F8,stroke:#27838A,stroke-width:3px
    style BACKEND fill:#EDF1FC,stroke:#5269A5,stroke-width:3px
    style AI fill:#F4EDFB,stroke:#8253AD,stroke-width:3px
    style EXTERNAL fill:#FFF7E9,stroke:#C18A31,stroke-width:3px
    style DATA fill:#ECF7EF,stroke:#3D8A59,stroke-width:3px
    style HUMAN fill:#FDF0F2,stroke:#B65B70,stroke-width:3px
    linkStyle default stroke:#53677D,stroke-width:2.5px
```

### 4.1.1 Detailed ticket lifecycle and AI processing workflow

**Diagram 2 — Detailed Ticket Lifecycle and AI Processing Workflow**

This workflow expands the overall architecture into the implemented ticket lifecycle: role-based intake, deferred analysis for client-submitted tickets, shared processing for support-team and CSV submissions, independent AI analysis stages, human review, supervised knowledge approval, and client resolution feedback.

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "background": "#F3F6FC",
    "fontFamily": "Arial",
    "fontSize": "23px",
    "lineColor": "#53677D",
    "textColor": "#172B4D"
  },
  "flowchart": {
    "htmlLabels": true,
    "nodeSpacing": 35,
    "rankSpacing": 50,
    "padding": 28,
    "curve": "linear",
    "useMaxWidth": true
  }
}}%%

flowchart TB
    START(["USER LOGIN"])
    ROLE{"Identify User Role"}
    START --> ROLE

    subgraph SUBMISSION["1. TICKET INTAKE"]
        direction LR
        CLIENT["CLIENT<br/>Submit Ticket"]
        SUPPORT["SUPPORT TEAM<br/>Create Ticket"]
        CSV["SUPPORT TEAM<br/>Upload CSV"]
        CLIENT_SAVE["Save Ticket<br/>Analysis Pending"]
        SUPPORT_PROCESS["process_ticket()<br/>Analysis Enabled"]
        CSV_PROCESS["Validate CSV<br/>Process Each Row"]
        CLIENT --> CLIENT_SAVE
        SUPPORT --> SUPPORT_PROCESS
        CSV --> CSV_PROCESS
    end

    ROLE --> CLIENT
    ROLE --> SUPPORT
    ROLE --> CSV
    CLIENT_SAVE --> QUEUE["Ticket Available<br/>for Support Team"]
    QUEUE --> MANUAL{"Support Team<br/>Starts Analysis?"}
    MANUAL -->|"Yes"| ANALYZE["Analyze Existing Ticket"]
    MANUAL -->|"Not yet"| WAIT["Ticket Remains<br/>Pending Analysis"]
    WAIT --> MANUAL
    SUPPORT_PROCESS --> PIPELINE
    CSV_PROCESS --> PIPELINE
    ANALYZE --> PIPELINE

    subgraph PROCESSING["2. SHARED TICKET PROCESSING — process_ticket()"]
        direction TB
        PIPELINE["AI ANALYSIS PIPELINE"]

        subgraph AI_ANALYSIS["AI / ML ANALYSIS"]
            direction LR

            subgraph CLASSIFICATION["CATEGORY CLASSIFICATION & TEAM RECOMMENDATION"]
                direction TB
                BART["BART<br/>Scope Check + Category"]
                GEMINI["Gemini<br/>Category Classification"]
                COMPARE["Compare Predictions<br/>Match / Disagreement / Review"]
                TEAM["Gemini<br/>Provisional Team Recommendation"]

                BART --> COMPARE
                GEMINI --> COMPARE
                GEMINI --> TEAM
            end

            SCOPE{"BART identifies<br/>ticket as in scope?"}

            subgraph RETRIEVAL["KNOWLEDGE RETRIEVAL"]
                direction TB
                DENSE["Dense Retrieval<br/>MiniLM Embeddings"]
                BM25["Keyword Retrieval<br/>BM25"]
                RRF["Rank Fusion<br/>RRF"]
                FILTER["Guidance Eligibility<br/>Dense Similarity ≥ 0.70<br/>+ Source Verification"]
                VERIFIED["Verified Historical<br/>Resolution Candidates"]
                DRAFT["Curated Draft<br/>Unverified Candidates"]
                RESULTS["Similar Issues &<br/>Eligible Resolution Guidance"]

                DENSE --> RRF
                BM25 --> RRF
                RRF --> FILTER
                FILTER --> VERIFIED
                FILTER --> DRAFT
                VERIFIED --> RESULTS
                DRAFT --> RESULTS
            end

            BART --> SCOPE
            SCOPE -->|"Yes"| DENSE
            SCOPE -->|"Yes"| BM25
            SCOPE -->|"No"| MANUAL_REVIEW["Manual Review Required<br/>No Knowledge Retrieval"]

            subgraph PRIORITY["PRIORITY DETECTION"]
                direction TB
                EXTRACT["Gemini Extracts Five Signals<br/>Security • Scope • Severity<br/>Business Impact • Workaround"]
                ENGINE["Python Deterministic<br/>Priority Engine"]
                PRIORITY_RESULT["Priority Result"]
                EXTRACT --> ENGINE
                ENGINE --> PRIORITY_RESULT
            end

            subgraph OTHER["ADDITIONAL ANALYSIS"]
                direction TB
                SENTIMENT["Sentiment Analysis<br/>Multilingual Model + spaCy"]
                SUMMARY["Gemini<br/>Ticket Summary"]
            end
        end

        PIPELINE --> BART
        PIPELINE --> GEMINI
        PIPELINE --> EXTRACT
        PIPELINE --> SENTIMENT
        PIPELINE --> SUMMARY

        TEAM --> OUTPUT
        RESULTS --> OUTPUT
        MANUAL_REVIEW --> OUTPUT
        PRIORITY_RESULT --> OUTPUT
        SENTIMENT --> OUTPUT
        SUMMARY --> OUTPUT

        OUTPUT["COMBINED ANALYSIS RESULTS"]
        OUTPUT --> PERSIST["Save Ticket & Analysis<br/>to PostgreSQL + pgvector"]
        PERSIST --> STATUS{"Analysis Status"}
        STATUS -->|"Complete"| READY["Analysis Ready"]
        STATUS -->|"Partial / Errors"| WARNING["Save Available Results<br/>and Analysis Warnings"]
    end

    subgraph REVIEW["3. SUPPORT TEAM REVIEW"]
        direction TB
        REVIEW_TICKET["Review Ticket & AI Results"]
        CATEGORY_REVIEW["Review / Confirm<br/>Classification"]
        PRIORITY_REVIEW["Review / Confirm<br/>Priority Signals"]
        TEAM_REVIEW["Review Recommended<br/>Support Team"]
        KB_REVIEW["Review Similar Tickets<br/>& Resolution Guidance"]

        REVIEW_TICKET --> CATEGORY_REVIEW
        REVIEW_TICKET --> PRIORITY_REVIEW
        REVIEW_TICKET --> TEAM_REVIEW
        REVIEW_TICKET --> KB_REVIEW
    end

    READY --> REVIEW_TICKET
    WARNING --> REVIEW_TICKET

    CATEGORY_REVIEW --> CATEGORY_CONFIRM["Submit Human<br/>Category Confirmation"]
    CATEGORY_CONFIRM --> CONFIRM_API["Confirmation API<br/>Validate Confirmed Categories"]
    CONFIRM_API --> FRESH_TEAM["Generate Fresh Team Recommendation<br/>Using Confirmed Categories"]

    subgraph RESOLUTION["4. RESOLUTION LIFECYCLE"]
        direction TB
        RECORD["Support Team Records<br/>Resolution Attempt"]
        OUTCOME{"Resolution<br/>Successful?"}
        UNSUCCESSFUL["Mark Attempt Unsuccessful<br/>Add Notes"]
        VERIFY["Support Team Verifies<br/>Resolution Attempt"]
        CANDIDATE["Create Pending<br/>Knowledge Candidate"]
        SUP_REVIEW["Supervisor Reviews<br/>Knowledge Candidate"]
        DECISION{"Approve Candidate?"}
        APPROVED["Approve & Publish to<br/>Historical Retrieval Corpus"]
        REJECTED["Reject Candidate<br/>Mark Unsuccessful"]
        RESOLVED["Ticket Marked Resolved<br/>Verified Current Resolution"]
        CLIENT_FEEDBACK{"Client Confirms<br/>Resolution?"}
        CONFIRMED["Resolution Confirmed"]
        REOPEN["Return Ticket to<br/>In Progress"]

        RECORD --> OUTCOME
        OUTCOME -->|"No"| UNSUCCESSFUL
        UNSUCCESSFUL --> RECORD
        OUTCOME -->|"Yes"| VERIFY
        VERIFY --> CANDIDATE
        CANDIDATE --> SUP_REVIEW
        SUP_REVIEW --> DECISION
        DECISION -->|"Approve"| APPROVED
        DECISION -->|"Reject"| REJECTED
        APPROVED --> RESOLVED
        REJECTED --> RECORD
        RESOLVED --> CLIENT_FEEDBACK
        CLIENT_FEEDBACK -->|"Yes"| CONFIRMED
        CLIENT_FEEDBACK -->|"No"| REOPEN
    end

    KB_REVIEW --> RECORD
    REOPEN --> RECORD

    subgraph STORAGE["5. PERSISTENCE"]
        direction LR
        TICKETS_DB[("Tickets & Analysis")]
        CONFIRM_DB[("Classification & Priority<br/>Confirmations")]
        KNOWLEDGE_DB[("Knowledge Base &<br/>Approved Resolutions")]
        BATCH_DB[("Upload Batches &<br/>Row Results")]
        FEEDBACK_DB[("Resolution Feedback")]
    end

    PERSIST --> TICKETS_DB
    CATEGORY_CONFIRM --> CONFIRM_DB
    PRIORITY_REVIEW --> CONFIRM_DB
    CSV_PROCESS --> BATCH_DB
    APPROVED --> KNOWLEDGE_DB
    CONFIRMED --> FEEDBACK_DB
    REOPEN --> TICKETS_DB

    classDef entry fill:#DCEBFF,stroke:#356AC3,stroke-width:3px,color:#17345B,font-size:22px;
    classDef process fill:#E1E8F8,stroke:#5269A5,stroke-width:3px,color:#26375F,font-size:21px;
    classDef ai fill:#EDE1F8,stroke:#8253AD,stroke-width:3px,color:#40255D,font-size:20px;
    classDef review fill:#F8E1E6,stroke:#B65B70,stroke-width:3px,color:#632A39,font-size:21px;
    classDef decision fill:#FFF0D8,stroke:#C18A31,stroke-width:3px,color:#63420E,font-size:21px;
    classDef external fill:#FFF0D8,stroke:#C18A31,stroke-width:3px,color:#63420E,font-size:21px;
    classDef success fill:#DDF1E2,stroke:#3D8A59,stroke-width:3px,color:#1B4B2C,font-size:21px;
    classDef storage fill:#DDF1E2,stroke:#3D8A59,stroke-width:3px,color:#1B4B2C,font-size:20px;

    class START,CLIENT,SUPPORT,CSV entry;
    class CLIENT_SAVE,SUPPORT_PROCESS,CSV_PROCESS,QUEUE,ANALYZE,WAIT,PIPELINE,OUTPUT,PERSIST process;
    class BART,GEMINI,COMPARE,TEAM,DENSE,BM25,RRF,FILTER,VERIFIED,DRAFT,RESULTS,EXTRACT,ENGINE,PRIORITY_RESULT,SENTIMENT,SUMMARY ai;
    class REVIEW_TICKET,CATEGORY_REVIEW,PRIORITY_REVIEW,TEAM_REVIEW,KB_REVIEW,CATEGORY_CONFIRM,CONFIRM_API,FRESH_TEAM,RECORD,VERIFY,CANDIDATE,SUP_REVIEW review;
    class ROLE,MANUAL,SCOPE,STATUS,OUTCOME,DECISION,CLIENT_FEEDBACK decision;
    class MANUAL_REVIEW external;
    class READY,CONFIRMED,APPROVED,RESOLVED success;
    class TICKETS_DB,CONFIRM_DB,KNOWLEDGE_DB,BATCH_DB,FEEDBACK_DB storage;

    style SUBMISSION fill:#EAF2FF,stroke:#356AC3,stroke-width:3px
    style PROCESSING fill:#F4EDFB,stroke:#8253AD,stroke-width:3px
    style AI_ANALYSIS fill:#FAF7FD,stroke:#A68BC0,stroke-width:2px
    style CLASSIFICATION fill:#F0E9FA,stroke:#8253AD,stroke-width:2px
    style RETRIEVAL fill:#F0E9FA,stroke:#8253AD,stroke-width:2px
    style PRIORITY fill:#F0E9FA,stroke:#8253AD,stroke-width:2px
    style OTHER fill:#F0E9FA,stroke:#8253AD,stroke-width:2px
    style REVIEW fill:#FDF0F2,stroke:#B65B70,stroke-width:3px
    style RESOLUTION fill:#FFF7E9,stroke:#C18A31,stroke-width:3px
    style STORAGE fill:#ECF7EF,stroke:#3D8A59,stroke-width:3px

    linkStyle default stroke:#53677D,stroke-width:2px
```

**Request flow:** The operator submits a ticket through the React interface. FastAPI validates and routes the request to the ticket service, which orchestrates the analysis stages. The AI/ML layer produces classification, sentiment, priority signals, summary, retrieval results, and team recommendations. The deterministic priority engine converts validated signals into a priority. Knowledge-base retrieval combines dense candidates from pgvector with BM25 lexical candidates using Reciprocal Rank Fusion (RRF). The BART scope decision determines whether retrieval proceeds; after RRF ranking, dense similarity and source-verification checks determine which candidates can provide resolution guidance. Gemini-dependent tasks call the external Gemini API. The frontend presents role-specific screens and actions; the API enforces record-level and operation-level authorization. The ticket service persists the ticket and available analysis results in PostgreSQL and returns the response to the frontend.

**Important boundary:** The AI/ML layer does not replace the application layer or database. It supplies analysis outputs to the ticket service; the service controls orchestration, warning handling, and persistence. Human category and priority confirmations remain separate operator workflows after initial analysis.

### 4.2 Major components and responsibilities

| Component | Responsibility |
|---|---|
| React frontend | Collects user input, displays tickets and AI analysis, supports human confirmation, and provides bulk-upload/batch workflows. |
| FastAPI application | Creates the API application, configures CORS, includes the central API router, and exposes root/health endpoints. |
| API route modules | Define HTTP endpoints for ticket analysis, sentiment, priority, summarization, knowledge-base operations, feedback, confirmations, ticket management, and bulk upload. |
| Ticket service | Orchestrates ticket analysis, captures per-stage warnings, persists ticket data, and constructs the submission response. |
| AI-engine modules | Encapsulate classification, Gemini extraction/generation, sentiment, priority rules, embeddings, retrieval, and team recommendation. |
| PostgreSQL | Stores submitted tickets and associated outputs, upload batches, confirmation records, feedback, and knowledge-base data. |
| Hybrid retrieval | Combines dense pgvector candidates and BM25 lexical candidates with Reciprocal Rank Fusion (RRF); applies the separate Dense evidence gate before exposing verified resolution guidance. |
| Gemini service | Provides generative model outputs for the configured AI tasks. |

### 4.3 Ticket submission data flow

This section summarizes how ticket requests move through the application layers. The detailed role-specific workflows are documented under [Feature 3.1 — Support ticket management](#752-feature-31--support-ticket-management), where Diagrams 3A–3C cover authentication and client submission, Support Team submission with AI processing, and existing-ticket analysis with role-based retrieval.

1. **Request and access validation:** The React frontend sends the ticket request to the FastAPI API. The API validates the authenticated user's role and the request payload.
2. **Ticket service orchestration:** The API passes the request to the ticket service. Client-created tickets are saved with analysis pending; Support Team submissions invoke the shared processing service with analysis enabled. Support Team can also request analysis for an existing client ticket.
3. **AI processing, when enabled:** The ticket service coordinates classification, knowledge-base retrieval, priority-signal extraction and deterministic priority calculation, sentiment analysis, team recommendation, and summarization. Individual analysis stages can report warnings where partial processing is supported.
4. **Persistence:** Ticket details and the available analysis results are stored in PostgreSQL. Related records, such as classification confirmations and upload-batch metadata, are persisted through their respective workflows.
5. **Response and presentation:** FastAPI returns the ticket and available processing results to the React frontend, which displays the information permitted for the signed-in role.

The three diagrams in Section 7.5.2 are the detailed workflow reference; this section intentionally provides only the cross-layer technical overview to avoid duplicating those diagrams.

### 4.4 AI/ML processing flow

The ticket service coordinates the AI/ML workflow for Support Team ticket submissions and for existing client-submitted tickets when an authorized Support Team member triggers analysis. The stages execute in the order shown below. The classification and knowledge-base pipeline groups several related operations; priority, sentiment and summary analysis then run as separate stages. Each stage has its own error handling, so a failure can produce partial analysis while later eligible stages continue.

```mermaid
flowchart TB
    A["Ticket Description"] --> B

    subgraph S1["1. Classification and Knowledge-Base Pipeline"]
        B["BART: Scope Detection and Category Prediction"]
        B --> C["Gemini: Category Analysis"]
        C --> D["Compare Predictions and Determine Classification Status"]
        D --> E["Team Recommendation<br/>Only when Gemini returns classified"]
        E --> F{"BART identifies ticket as in scope?"}
        F -->|"Yes"| G["Dense Retrieval + BM25 Retrieval"]
        G --> H["RRF Fusion and Candidate Ranking"]
        H --> I["Dense Threshold and Guidance Eligibility"]
        F -->|"No"| J["Skip Knowledge-Base Retrieval"]
    end

    I --> K
    J --> K

    subgraph S2["2. Priority Analysis"]
        K["Gemini Extracts Five Impact Signals"]
        K --> L["Validate Signals"]
        L --> M["Deterministic Python Priority Engine"]
    end

    M --> N

    subgraph S3["3. Sentiment and Summary"]
        N["Local Sentiment Model"]
        N --> O["Gemini Summary Generation"]
    end

    O --> P["Collect Available Results and Warnings"]
    P --> Q[("Persist Ticket and Analysis in PostgreSQL")]
    Q --> R["Return Analysis Results"]
```

**Processing details and implementation boundaries:**

1. **Classification:** BART first performs scope detection and, for in-scope requests, predicts a category. Gemini then analyses the ticket and returns its category result. The pipeline compares the model outputs and records a classification status such as matched, disagreement, out of scope, or unavailable/review. These are model predictions; an authorized human confirmation is a separate workflow described in Diagram 4D.
2. **Team recommendation:** When Gemini returns a classified result, the pipeline requests a provisional team recommendation using the Gemini category context, identified issues and ticket description. The recommendation is advisory, not an automatic ticket assignment. After a human category confirmation, the confirmation workflow can request an updated recommendation using the confirmed categories.
3. **Knowledge-base retrieval:** Retrieval proceeds when BART identifies the ticket as in scope. Dense retrieval uses sentence embeddings and pgvector; BM25 performs lexical retrieval. Reciprocal Rank Fusion (RRF) combines and ranks the candidate lists. RRF determines candidate ordering; it does not apply the resolution-guidance threshold. The Dense similarity threshold (0.70) and source eligibility rules determine whether a candidate can expose resolution guidance. If BART identifies the ticket as out of scope, retrieval is skipped. When model scope results disagree, the pipeline can return a manual-review result without retrieval candidates.
4. **Priority analysis:** Gemini extracts five evidence-based signals: Security, Scope, Severity, Business Impact and Workaround. The application validates the signal fields and values, then the deterministic Python priority engine assigns Critical, High, Medium or Low, or returns Review when evidence is insufficient or conflicting. Gemini does not assign the priority, and sentiment is not an input to the priority engine.
5. **Sentiment and summary:** The configured local sentiment model analyses the ticket description. Gemini then generates a concise summary using the original description and available classification context. These are separate stages and neither determines the ticket priority.
6. **Failure handling and persistence:** The service catches failures in the classification/knowledge-base, priority, sentiment and summary stages independently, logs the exception and adds a warning. It then persists the ticket with the available analysis fields. The analysis status is `analyzed` when no warnings were recorded, `partial` when one or more stages failed, and `pending` when analysis was not run. A database insertion failure prevents successful completion of the request.
7. **Role-specific entry points:** Support Team submissions run the analysis pipeline during ticket creation. Client submissions are initially stored without AI analysis and returned with `pending` status; an authorized Support Team member can trigger analysis later for an eligible existing ticket. CSV rows accepted by the bulk-upload workflow also use the shared ticket-processing service with analysis enabled.

**Important distinction:** Human category confirmation and priority confirmation are not steps in this initial automated analysis pipeline. They are separate review workflows documented in Sections 4.6.5 and 4.6.6 and in the corresponding feature diagrams in Section 7.5.

### 4.5 Data-flow boundaries

- The frontend communicates with the backend through HTTP endpoints; it does not connect directly to PostgreSQL or call Gemini directly.
- The backend validates incoming requests and coordinates the AI engine.
- AI-engine modules return structured Python results to backend services.
- PostgreSQL is the persistence boundary for ticket records and review history.
- pgvector search is performed against the knowledge-base embedding data in PostgreSQL.
- External Gemini requests leave the application boundary; credentials must be held by the backend environment and never exposed to the browser.

---

### 4.6 Architecture views for technical handover

The high-level diagram above explains the main runtime layers. The following views separate user interaction, application boundaries, internal processing, persistence, and operational workflows. Each diagram answers a different architecture question; they are complementary rather than duplicate drawings.

#### 4.6.1 System context — who interacts with SupportIQ?

The system-context view identifies the three user roles that interact with SupportIQ and the external AI service. Application processing, local models, and persistent storage are shown inside the SupportIQ system boundary.

```mermaid
flowchart LR
    CLIENT["Client"]
    SUPPORT["Support Team"]
    SUPERVISOR["Supervisor"]

    subgraph SYS["SUPPORTIQ SYSTEM"]
        direction TB
        APP["SupportIQ Web Application<br/>React + FastAPI"]
        AI["AI / ML Processing<br/>Local Models and Analysis"]
        DATA[("PostgreSQL + pgvector")]

        APP <--> AI
        APP <--> DATA
        AI <--> DATA
    end

    GEMINI["Google Gemini API"]

    CLIENT -->|"Submit tickets<br/>View own tickets and status"| APP
    SUPPORT -->|"Submit and analyse tickets<br/>Manage tickets and review insights"| APP
    SUPERVISOR -->|"Oversee tickets<br/>Review decisions and knowledge"| APP

    AI -->|"Inference requests"| GEMINI
    GEMINI -->|"Generated analysis"| AI
```

**How to explain it:** “Clients, Support Team members and Supervisors interact with SupportIQ according to their roles. The SupportIQ system contains the web application, backend processing, local AI/ML models and PostgreSQL storage. It communicates with Google Gemini for language-based analysis and generation. Users access the application through its interface; they do not connect directly to the database or AI provider.”

#### 4.6.2 Container view — what runs as separate application parts?

This view separates the browser-based frontend, backend application, database runtime, and external inference provider. The AI capabilities and local models are modules and runtime components within the backend—not independently deployed microservices.

```mermaid
flowchart LR
    subgraph CLIENT["CLIENT ENVIRONMENT"]
        BROWSER["Web Browser<br/>React 19 Application"]
    end

    subgraph BACKEND["BACKEND APPLICATION RUNTIME"]
        API["FastAPI Application<br/>API Routes"]
        SERVICE["Ticket Service<br/>Workflow Coordination"]
        AI["AI Engine Modules<br/>Classification · Retrieval<br/>Priority · Sentiment · Summary<br/>Team Recommendation"]
        LOCAL["Local Model Runtime<br/>BART · Sentiment Model<br/>Sentence Transformer"]

        API --> SERVICE
        SERVICE --> AI
        AI --> LOCAL
    end

    subgraph DATABASE["DATABASE RUNTIME"]
        DB[("PostgreSQL<br/>pgvector Extension")]
    end

    GEMINI["Google Gemini API<br/>External Service"]

    BROWSER <-->|"HTTP Requests / JSON Responses"| API
    SERVICE <-->|"SQL Queries / Records"| DB
    AI <-->|"Knowledge Retrieval / Embeddings"| DB
    AI <-->|"Inference Requests / Responses"| GEMINI
```

**How to explain it:** “The React frontend runs in the user's browser and communicates with the FastAPI backend over HTTP. FastAPI routes pass application work to the ticket service, which coordinates the AI engine modules. Local models run within backend processing, while PostgreSQL stores application data and pgvector supports vector retrieval. Gemini is called as an external inference service. BM25 is part of the retrieval implementation, not a separate container. Vite supports frontend development and builds; it is not shown as a separate production runtime.”

#### 4.6.3 Component view — how is the backend divided?

The backend is organised into API route modules, application coordination, and AI engine modules. These are logical code components within the FastAPI application, not independently deployed services.

```mermaid
flowchart TB
    subgraph API["API LAYER — backend/app/api"]
        ROUTER["Central API Router"]
        AUTH["Authentication & Access Routes"]
        TICKETS["Ticket Management Routes"]
        BULK["Bulk Upload Routes"]
        ANALYSIS["Analysis & Confirmation Routes"]
        KB["Knowledge Base & Resolution Routes"]

        ROUTER --> AUTH
        ROUTER --> TICKETS
        ROUTER --> BULK
        ROUTER --> ANALYSIS
        ROUTER --> KB
    end

    subgraph APP["APPLICATION COORDINATION"]
        SECURITY["Security Dependencies<br/>JWT · Role Checks"]
        SERVICE["Ticket Service<br/>Submission · Analysis · Persistence"]
    end

    subgraph AI["AI ENGINE — ai_engine"]
        PIPELINE["Classification & Knowledge Pipeline"]
        PRIORITY["Priority Processing<br/>Gemini Signal Extraction + Python Rules"]
        SENTIMENT["Sentiment Analysis"]
        SUMMARY["Ticket Summarization"]
        TEAM["Team Recommendation"]
        RETRIEVAL["Hybrid Retrieval<br/>Dense Search · BM25 · RRF"]
    end

    subgraph MODELS["MODEL EXECUTION"]
        BART["BART Classifier"]
        LOCAL["Sentiment & Embedding Models"]
    end

    DB[("PostgreSQL<br/>pgvector")]
    GEMINI["Google Gemini API"]

    TICKETS --> SERVICE
    BULK --> SERVICE

    AUTH --> SECURITY
    TICKETS --> SECURITY
    BULK --> SECURITY
    ANALYSIS --> SECURITY
    KB --> SECURITY

    SERVICE --> PIPELINE
    SERVICE --> PRIORITY
    SERVICE --> SENTIMENT
    SERVICE --> SUMMARY

    PIPELINE --> BART
    PIPELINE --> TEAM
    PIPELINE --> RETRIEVAL
    SENTIMENT --> LOCAL
    RETRIEVAL --> LOCAL

    PIPELINE --> GEMINI
    PRIORITY --> GEMINI
    SUMMARY --> GEMINI
    TEAM --> GEMINI

    AUTH --> DB
    TICKETS --> DB
    ANALYSIS --> DB
    KB --> DB
    SERVICE --> DB
    RETRIEVAL --> DB
```

**How to explain it:** “The central router registers the backend's API route modules. These routes handle HTTP requests and use security dependencies for authentication and role checks. Ticket submission and analysis are coordinated by the ticket service, while other route modules also perform their own database operations where required. The AI engine separates classification, priority, sentiment, summarization, team recommendation, and hybrid retrieval into focused modules. Local models run within the backend, while Gemini provides external inference. PostgreSQL and pgvector support operational data and semantic retrieval.”


#### 4.6.4 Data model / entity relationship view

The SupportIQ PostgreSQL database uses a relational model with `submitted_tickets` as the central operational ticket table. The current schema contains 13 tables. Nine tables participate in declared foreign-key relationships, while four tables remain independent of those relationships.

The detailed database ERD, including the verified foreign-key mappings and table notes, is maintained separately to keep the full schema readable:

**[SupportIQ Database ERD](DATABASE_ERD.md)**

The ERD documents the 19 foreign-key constraints observed in the active `public` schema. It distinguishes database-enforced relationships from application-level associations and does not infer relationships solely from matching field values.

#### 4.6.5 Category review and human confirmation workflow

The classification review interface allows authorized Support Team members and Supervisors to inspect the BART and Gemini predictions and submit the final primary and secondary categories. The FastAPI confirmation endpoint validates the selected categories and the user's access to the ticket, then records the human decision in `classification_confirmations` and updates the corresponding ticket in `submitted_tickets`.

After the confirmed categories are saved, the backend requests a support-team recommendation using that confirmed category context. Team recommendation is advisory rather than an automatic ticket assignment. If the recommendation service is unavailable or fails, the classification confirmation remains saved and the response reports the recommendation status.

The detailed role-based review, validation, confirmation, persistence, and recommendation sequence is documented in **Diagram 4D — Human Review and Classification Confirmation** under [Section 7.5.3 — Feature 3.2: Intelligent ticket classification](#753-feature-32-intelligent-ticket-classification).
#### 4.6.6 Priority decision workflow

Priority detection separates evidence extraction from the final priority decision:

- **Signal extraction:** Gemini extracts five evidence-based signals from the ticket: Security, Scope, Severity, Business Impact and Workaround. Gemini does not assign the priority.
- **Deterministic decision:** The Python priority engine evaluates the validated signals and determines Critical, High, Medium or Low. If the available evidence is insufficient or ambiguous, the result is Review. Sentiment is not used in this calculation.
- **Human review and confirmation:** Support Team members and Supervisors can review and correct the extracted signals. The FastAPI confirmation endpoint validates the user's role and ticket access, recalculates the priority using the same deterministic engine, and persists the confirmed signals, priority and confirmation status in `submitted_tickets`. Support Team members can confirm tickets assigned to them; Supervisors can confirm any ticket. Clients do not have access to the priority review controls.

The detailed extraction and decision flow, followed by the human review and persistence flow, are shown in **Diagrams 6A and 6B in Section 7.5.5**.

#### 4.6.7 Knowledge-base retrieval workflow — hybrid production pipeline

```mermaid
flowchart TD
    Q["Ticket text or search query"] --> PRE["Normalize query text"]
    PRE --> EMB["all-MiniLM-L6-v2 embedding"]
    PRE --> TOK["Lexical tokenization"]
    EMB --> DENSE["Dense vector retrieval<br/>pgvector cosine similarity"]
    TOK --> BM25["BM25 lexical retrieval"]
    DENSE --> RRF["Reciprocal Rank Fusion (RRF)"]
    BM25 --> RRF
    RRF --> TOP["Rank fused candidates<br/>top_k default 5, allowed 1–10"]
    TOP --> GATE{"Eligible evidence and Dense score >= 0.70?"}
    GATE -->|"Verified historical resolution"| VERIFIED["Expose verified resolution guidance<br/>with source ticket and resolution metadata"]
    GATE -->|"Draft / below threshold / no Dense score"| DISCOVERY["Discovery-only candidate or manual review<br/>do not expose unverified guidance"]
    VERIFIED --> OUT["Return ranked results and retrieval status"]
    DISCOVERY --> OUT
```

**How to explain it:** “The production retriever is hybrid-only. It runs dense semantic retrieval and BM25 lexical retrieval, then combines their ranked lists with Reciprocal Rank Fusion. The 0.70 Dense similarity threshold is a separate evidence gate for exposing resolution guidance; it is not the RRF ranking formula and does not mean BM25 scores are cosine similarity. Only eligible verified historical resolutions can expose actionable resolution guidance. Draft candidates or candidates below the Dense threshold can remain discovery-only or lead to manual review. A result is not proof that a suggested resolution is correct.”

**Implementation boundary:** The application currently uses the hybrid retrieval pipeline; there is no Dense-only production mode or runtime switch. The Knowledge Base contains 864 Draft records and zero Verified curated records in the recorded database check. Those records must not be promoted merely to make recommendations appear. Verified historical ticket resolutions are a distinct source and are subject to their own metadata and threshold checks.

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
- A Dense similarity threshold of 0.70, together with source-eligibility rules, determines whether a retrieved candidate can provide resolution guidance. It does not control RRF ranking or independently determine whether a ticket requires manual review.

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

The following table summarizes selected primary operational tables used by SupportIQ. It is not a complete inventory of the database schema.

| Table | Purpose | Main data |
|---|---|---|
| `submitted_tickets` | Central ticket and analysis record | Ticket ID/title/description, customer fields, lifecycle and analysis status, BART/Gemini/confirmed categories, priority signals and confirmed signals, priority, sentiment, summary, team recommendation, similar tickets, accepted resolutions, source/batch metadata, timestamps. |
| `knowledge_base` | Knowledge-base issue and variation records | Canonical issue information, query variations, and vector embeddings used for similarity retrieval. |
| `upload_batches` | CSV upload tracking | Batch ID, source filename, total/successful/failed/skipped row counts, batch status, upload/completion timestamps. |
| `classification_confirmations` | Human category-review history | Original description, model category outputs, confirmed primary/secondary categories, and creation timestamp. |
| `recommendation_feedback` | Recommendation feedback | Feedback associated with a recommendation/ticket workflow. |

The complete database ERD documents all 13 tables and the 19 foreign-key relationships verified in the active `public` schema. It also distinguishes database-enforced relationships from application-level associations. Refer to the [SupportIQ Database ERD](DATABASE_ERD.md) for the complete documented database structure.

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


### 7.5 Role-based access model and feature workflows

SupportIQ has three application roles: **Supervisor**, **Support Team**, and **Client**. The frontend changes navigation and available actions according to the signed-in role, while FastAPI authorization remains the security boundary. Hiding a menu item is not a substitute for backend authorization. The client-facing ticket detail response omits internal analysis fields; unauthorized access to protected operations is rejected by the API.

#### 7.5.1 Role and screen access summary

| Application area | Supervisor | Support Team | Client |
|---|---|---|---|
| Dashboard | Dashboard for the records permitted to the supervisor role | Dashboard for the records permitted to the support-team role | Dashboard for the records permitted to the client role |
| Ticket navigation | Tickets | Assigned Tickets | My Tickets |
| Submit ticket | Available | Available | Available |
| Ticket details | Operational details and available AI analysis | Operational details and available AI analysis for accessible tickets | Own-ticket fields permitted by the API; internal analysis is hidden |
| Category confirmation and category administration | Supervisor action; category management is in Supervisor Tools | Can review ticket information; cannot administer categories | No internal confirmation/administration controls |
| Priority signal confirmation | Supervisor action | Review/read access as permitted by ticket workflow | No internal confirmation controls |
| Team recommendation / similar issues / summary | Internal analysis views | Internal analysis views for accessible tickets | Internal analysis is not exposed in the client ticket-detail response |
| Resolution recommendation feedback | Authorized internal workflow | Authorized internal workflow where permitted by API | Forbidden; client feedback request was verified as HTTP 403 |
| Bulk upload and batch tools | Supervisor navigation includes Bulk Upload | Support Team navigation includes Bulk Upload | Not available |
| Supervisor Tools / support-account and category management | Available | Not available | Not available |

**Authorization evidence and boundaries:** Browser checks confirmed role-specific navigation for all three roles. API checks confirmed support-team/client roles receive HTTP 403 for category creation, client-role recommendation feedback receives HTTP 403, and a support user cannot retrieve another user's upload batch (the batch-detail endpoint returns 404 without disclosing batch data). The role matrix describes the implemented UI intent and recorded authorization checks; where a permission is not explicitly listed as tested, do not interpret the table as proof of every endpoint permutation.

#### 7.5.2 Feature 3.1 — Support ticket management

**Purpose:** Create, list, open, and update support tickets while enforcing role-scoped visibility. Clients work with their own requests; support agents work from their assigned-ticket workspace; supervisors use the broader ticket-management workspace. The API applies authorization and data scoping before returning records.

**Diagram 3A — Authentication and Client Ticket Submission**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'20px','actorFontSize':'20px','messageFontSize':'18px','noteFontSize':'18px'},'sequence':{'actorMargin':100,'width':220,'height':85,'boxMargin':20,'messageMargin':45,'noteMargin':25}}}%%
sequenceDiagram
    autonumber
    actor C as Client
    actor ST as Support Team
    actor S as Supervisor
    participant UI as React Frontend
    participant API as FastAPI
    participant TS as Ticket Service
    participant DB as PostgreSQL / pgvector

    rect rgb(235, 242, 250)
        Note over C,DB: 1. Authentication and Role-Based Access

        C->>UI: Login
        ST->>UI: Login
        S->>UI: Login

        UI->>API: POST /api/auth/login
        API->>DB: Verify user credentials and account status
        DB-->>API: User role and account details
        API-->>UI: JWT token and user information

        UI->>UI: Identify role and display permitted navigation
    end

    rect rgb(235, 248, 241)
        Note over C,DB: 2. Client Ticket Submission

        C->>UI: Submit ticket
        UI->>API: POST /api/tickets
        API->>API: Validate JWT and client role
        API->>API: Validate request using Pydantic
        API->>TS: Save ticket (run_analysis=False)
        TS->>DB: Insert ticket with client_id
        DB-->>TS: Saved ticket identifier and timestamps
        TS-->>API: Ticket details (analysis pending)
        API-->>UI: JSON response
        UI-->>C: Display submitted ticket
    end
```

**Diagram 3B — Support Team Submission and AI Processing**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'20px','actorFontSize':'20px','messageFontSize':'18px','noteFontSize':'18px'},'sequence':{'actorMargin':100,'width':220,'height':85,'boxMargin':20,'messageMargin':45,'noteMargin':25}}}%%
sequenceDiagram
    autonumber
    actor ST as Support Team
    participant UI as React Frontend
    participant API as FastAPI
    participant TS as Ticket Service
    participant AI as AI Engine
    participant DB as PostgreSQL / pgvector
    participant GEM as Gemini API

    rect rgb(255, 247, 232)
        Note over ST,GEM: 3. Support Team Ticket Submission and AI Processing

        ST->>UI: Submit ticket
        UI->>API: POST /api/tickets
        API->>API: Validate JWT and support_team role
        API->>API: Validate request using Pydantic
        API->>TS: process_ticket(request, run_analysis=True)

        TS->>AI: Category and knowledge-base analysis

        AI->>GEM: Gemini classification and team recommendation
        GEM-->>AI: Model response

        AI->>DB: Dense vector candidate retrieval
        DB-->>AI: Dense candidates

        AI->>AI: BM25 lexical retrieval
        AI->>AI: Reciprocal Rank Fusion (RRF)
        AI->>AI: Apply separate dense evidence gate

        TS->>GEM: Extract priority signals and generate summary
        GEM-->>TS: Structured signals and summary

        TS->>AI: Determine priority using deterministic rules
        AI-->>TS: Priority, reason, and rule

        TS->>AI: Sentiment inference
        AI-->>TS: Sentiment and score

        TS->>DB: Insert ticket and analysis fields
        DB-->>TS: Saved ticket identifiers and timestamps

        TS-->>API: Ticket, analysis, warnings
        API-->>UI: JSON response
        UI-->>ST: Display ticket analysis
    end
```

**Diagram 3C — Existing Ticket Analysis and Role-Based Retrieval**

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontSize':'20px','actorFontSize':'20px','messageFontSize':'18px','noteFontSize':'18px'},'sequence':{'actorMargin':100,'width':220,'height':85,'boxMargin':20,'messageMargin':45,'noteMargin':25}}}%%
sequenceDiagram
    autonumber
    actor C as Client
    actor ST as Support Team
    actor S as Supervisor
    participant UI as React Frontend
    participant API as FastAPI
    participant TS as Ticket Service
    participant AI as AI Engine
    participant DB as PostgreSQL / pgvector

    rect rgb(243, 237, 250)
        Note over ST,DB: 4. Analyse an Existing Client Ticket

        ST->>UI: Open pending ticket and request analysis
        UI->>API: POST /api/tickets/{ticket_id}/analyze
        API->>API: Validate JWT and support_team role
        API->>TS: Analyze existing ticket
        TS->>AI: Run AI analysis pipeline
        Note over TS,AI: Classification, retrieval, priority, sentiment and summary
        AI-->>TS: Analysis results
        TS->>DB: Save analysis fields and status
        DB-->>TS: Updated ticket record
        TS-->>API: Updated ticket and analysis
        API-->>UI: JSON response
        UI-->>ST: Display analyzed ticket
    end

    rect rgb(235, 242, 250)
        Note over C,DB: 5. Role-Based Ticket Retrieval

        C->>UI: Open My Tickets
        UI->>API: GET /api/tickets
        API->>API: Validate client role and filter by client_id
        API->>DB: Retrieve own tickets
        DB-->>API: Client ticket records
        API-->>UI: Ticket list
        UI-->>C: Display own tickets

        ST->>UI: Open Assigned Tickets
        UI->>API: GET /api/tickets
        API->>API: Validate support_team role and apply ticket scope
        API->>DB: Retrieve assigned and eligible unassigned client tickets
        DB-->>API: Accessible ticket records
        API-->>UI: Ticket list
        UI-->>ST: Display accessible tickets

        S->>UI: Open Tickets
        UI->>API: GET /api/tickets
        API->>API: Validate supervisor role
        API->>DB: Retrieve all tickets
        DB-->>API: All ticket records
        API-->>UI: Ticket list
        UI-->>S: Display all tickets
    end
```

**UI sequence:** Sign in → role-specific ticket navigation → client submits a ticket for later analysis, or Support Team submits a ticket and triggers AI processing → Support Team can also analyse an existing client ticket → open an accessible ticket → review the permitted ticket fields → perform an authorized status transition → refresh/reopen to verify persisted status.

**Data and API:** Ticket creation is handled by `POST /api/tickets`. Client submissions are saved with analysis pending; Support Team submissions invoke the shared ticket-processing service with analysis enabled. Support Team can analyse an existing ticket through `POST /api/tickets/{ticket_id}/analyze`. Listing and detail use the ticket routes; status changes use `PATCH /api/tickets/{ticket_id}/status`. Ticket records and available analysis are stored in `submitted_tickets`. The client detail response hides internal analysis fields. A successful status change is persisted and must remain visible after refresh.

#### 7.5.3 Feature 3.2 — Intelligent ticket classification

**Purpose:** Generate category suggestions using BART and Gemini, compare their outputs, and let authorized Support Team members or Supervisors confirm the final primary and secondary categories. Supervisors manage the dynamic category configuration. The four diagrams below cover configuration, model comparison, result persistence, and human confirmation.

##### Diagram 4A — Dynamic Classification Category Configuration

This diagram shows how a Supervisor creates a category and how the active category list is made available to classification and ticket-review workflows.

```mermaid
flowchart TB
    A["Supervisor Login"]
    B["Supervisor Workspace"]
    C["Manage Ticket Categories"]
    D["Enter Category Name and Description"]
    E["POST /classification-categories"]
    F{"Supervisor authorization"}
    G["Validate category fields"]
    H[("PostgreSQL<br/>classification_categories")]
    I["Category Created"]
    J["Refresh Active Categories"]
    K["GET /classification-categories"]
    L["Load Categories"]
    M["Display Active Categories"]
    N["BART and Gemini Classification"]
    O["Ticket Category Review"]

    A --> B --> C
    C --> D --> E --> F
    F -->|Authorized| G
    F -->|Unauthorized| X["Reject Request"]
    G -->|Valid| H
    G -->|Invalid| Y["Return Validation Error"]
    H --> I --> J
    J --> K --> L --> M
    H -.-> L
    M --> N
    M --> O

    classDef actor fill:#E8F1FF,stroke:#3569A8,color:#17365D,stroke-width:2px
    classDef process fill:#F0ECFF,stroke:#7053A6,color:#35245E,stroke-width:2px
    classDef database fill:#E8EEF2,stroke:#607D8B,color:#263943,stroke-width:2px
    classDef outcome fill:#E8F5E9,stroke:#43834A,color:#24552A,stroke-width:2px
    classDef error fill:#FCE8E8,stroke:#B94A48,color:#702B2B,stroke-width:2px

    class A,B,C,D actor
    class E,F,G,J,K,L process
    class H database
    class I,M,N,O outcome
    class X,Y error
```

##### Diagram 4B — Parallel AI Classification and Prediction Comparison

This diagram shows the independent BART and Gemini predictions, their comparison, and the resulting classification status. A matched prediction is not automatically a human-confirmed classification.

```mermaid
flowchart TB
    A(["Ticket Description"])

    subgraph PARALLEL["PARALLEL CLASSIFICATION"]
        direction LR
        B["BART Classifier<br/>Zero-shot category prediction<br/>Scope detection"]
        C["Gemini Classifier<br/>Primary and secondary categories<br/>Identified issues and reasoning"]
    end

    A --> B
    A --> C
    B --> D["Classification Comparison"]
    C --> D
    D --> E{"Compare model results"}

    E -->|"Gemini unavailable"| F["VALIDATION UNAVAILABLE"]
    E -->|"Gemini requests review"| G["REVIEW"]
    E -->|"Both models out of scope"| H["OUT OF SCOPE"]
    E -->|"Only one model says out of scope"| I["DISAGREEMENT"]
    E -->|"Both in scope: primary categories match"| J["MATCHED"]
    E -->|"Both in scope: primary categories differ"| K["DISAGREEMENT"]

    subgraph RESULTS["CLASSIFICATION RESULTS"]
        direction LR
        F
        G
        I
        K
        J
        H
    end

    F --> L["Persist BART and Gemini outputs<br/>Comparison and classification status"]
    G --> L
    I --> L
    K --> L
    J --> L
    H --> L

    L --> M{"Review required?"}
    M -->|"Yes: disagreement, review,<br/>or validation unavailable"| N["Support Team / Supervisor<br/>Human review"]
    M -->|"No: matched or out of scope"| O["Retain model classification status"]

    N --> P["Classification confirmation<br/>handled in Diagram 4D"]
    O --> Q(["Classification Processing Complete"])
    P --> Q

    classDef input fill:#E8F1FF,stroke:#3569A8,color:#17365D,stroke-width:2px
    classDef model fill:#E9F5FF,stroke:#2878A8,color:#123B56,stroke-width:2px
    classDef process fill:#F0ECFF,stroke:#7053A6,color:#35245E,stroke-width:2px
    classDef decision fill:#FFF3D9,stroke:#B88628,color:#62430B,stroke-width:2px
    classDef review fill:#FCE8E8,stroke:#B94A48,color:#702B2B,stroke-width:2px
    classDef result fill:#E8F5E9,stroke:#43834A,color:#24552A,stroke-width:2px
    classDef storage fill:#E8EEF2,stroke:#607D8B,color:#263943,stroke-width:2px

    class A input
    class B,C model
    class D,L process
    class E,M decision
    class F,G,I,K review
    class H,J,O,Q result
    class N,P storage
```

##### Diagram 4C — Classification Result Processing and Persistence

This diagram details the combined classification object and the classification fields mapped to the ticket record. The combined analysis object contains more information than the individual ticket-table columns shown below.

```mermaid
flowchart TB
    A(["BART and Gemini Predictions"])

    subgraph BART["BART CLASSIFICATION OUTPUT"]
        direction TB
        B1["Predicted primary category"]
        B2["Category confidence score"]
        B3["Scope status"]
    end

    subgraph GEMINI["GEMINI CLASSIFICATION OUTPUT"]
        direction TB
        C1["Primary category"]
        C2["Secondary categories"]
        C3["Identified issues"]
        C4["Reason and classification status"]
    end

    A --> B1
    A --> C1

    B1 --> D["combine_classifications()"]
    B2 --> D
    B3 --> D
    C1 --> D
    C2 --> D
    C3 --> D
    C4 --> D

    D --> E["Build combined classification result"]

    subgraph COMBINED["COMBINED CLASSIFICATION RESULT"]
        direction TB
        E1["bart: original BART output"]
        E2["gemini: original Gemini output"]
        E3["comparison: primary_match and reason"]
        E4["classification_status"]
        E5["review_required"]
        E6["confirmed_classification: initially null"]
    end

    E --> E1
    E --> E2
    E --> E3
    E --> E4
    E --> E5
    E --> E6

    E1 --> F["Ticket Service"]
    E2 --> F
    E3 --> F
    E4 --> F
    E5 --> F
    E6 --> F

    F --> G["Map classification values for storage"]

    subgraph DB["POSTGRESQL — submitted_tickets"]
        direction TB
        G1["bart_primary_category"]
        G2["bart_category_score"]
        G3["gemini_primary_category"]
        G4["gemini_secondary_categories"]
        G5["classification_status"]
    end

    G --> G1
    G --> G2
    G --> G3
    G --> G4
    G --> G5

    G1 --> H[("Persist ticket and classification data")]
    G2 --> H
    G3 --> H
    G4 --> H
    G5 --> H

    H --> I(["Classification data available for ticket review"])

    classDef model fill:#E8F1FF,stroke:#3569A8,color:#17365D,stroke-width:2px
    classDef process fill:#F0ECFF,stroke:#7053A6,color:#35245E,stroke-width:2px
    classDef data fill:#E9F5E9,stroke:#43834A,color:#24552A,stroke-width:2px
    classDef storage fill:#E8EEF2,stroke:#607D8B,color:#263943,stroke-width:2px

    class A,B1,B2,B3,C1,C2,C3,C4 model
    class D,E,F,G process
    class E1,E2,E3,E4,E5,E6 data
    class G1,G2,G3,G4,G5,H storage
    class I data
```

##### Diagram 4D — Human Review and Classification Confirmation

This diagram shows the ticket-detail review interface, category selection, role and ticket-access checks, team recommendation regeneration, and persistence of the human confirmation.

```mermaid
flowchart TB
    A(["Ticket Analysis Available"])
    B["Ticket Details — Category Confirmation"]
    C["Display BART and Gemini Predictions"]
    D["Load Active Categories<br/>GET /classification-categories"]
    E["Select Confirmed Primary Category"]
    F["Select Secondary Categories"]
    G["Submit Confirmation<br/>POST /tickets/{ticket_id}/confirm-classification"]

    A --> B --> C
    B --> D
    C --> E
    D --> E
    E --> F --> G

    G --> H{"Role authorization"}
    H -->|Support Team or Supervisor| I["Validate category selections"]
    H -->|Unauthorized| X["Reject Request"]

    I --> J{"Valid categories?"}
    J -->|No| Y["Return Validation Error"]
    J -->|Yes| K["Fetch and Lock Ticket<br/>FOR UPDATE"]

    K --> L{"Ticket access permitted?"}
    L -->|No| Z["Ticket Not Found / Not Accessible"]
    L -->|Yes| M["Generate Team Recommendation<br/>Using Confirmed Categories"]

    M --> N{"Recommendation generated?"}
    N -->|Yes| O["Recommendation Available"]
    N -->|No| P["Recommendation Unavailable<br/>or Failed"]

    O --> Q["Insert Classification Confirmation"]
    P --> Q

    Q --> R[("classification_confirmations")]
    R --> S["Update submitted_tickets"]
    S --> T["Save Confirmed Primary and<br/>Secondary Categories"]
    T --> U["Set classification_status = confirmed"]
    U --> V["Save confirmation_id and<br/>team_recommendation"]
    V --> W(["Return Confirmation Result"])

    classDef actor fill:#E8F1FF,stroke:#3569A8,color:#17365D,stroke-width:2px
    classDef process fill:#F0ECFF,stroke:#7053A6,color:#35245E,stroke-width:2px
    classDef decision fill:#FFF3D9,stroke:#B88628,color:#62430B,stroke-width:2px
    classDef database fill:#E8EEF2,stroke:#607D8B,color:#263943,stroke-width:2px
    classDef success fill:#E8F5E9,stroke:#43834A,color:#24552A,stroke-width:2px
    classDef error fill:#FCE8E8,stroke:#B94A48,color:#702B2B,stroke-width:2px

    class A,B,C,D,E,F actor
    class G,I,K,M,Q,S,T,U,V process
    class H,J,L,N decision
    class R database
    class O,W success
    class P,X,Y,Z error
```

**UI sequence:** Open ticket details → inspect the BART and Gemini predictions → load the active category list → select the confirmed primary and any secondary categories → submit confirmation. The confirmation endpoint permits Support Team and Supervisor roles, validates the selected categories, checks ticket access, and locks the ticket while saving the decision. It then requests a team recommendation using the confirmed categories. If that recommendation call fails, the classification confirmation is still saved and the response reports the recommendation's unavailable/failed state.

**Data and API:** Category administration uses `GET /api/classification-categories` and supervisor-only `POST /api/classification-categories`. Ticket confirmation uses `POST /api/tickets/{ticket_id}/confirm-classification`. The ticket stores BART and Gemini prediction fields, classification status, confirmed primary/secondary categories, confirmation ID, and team recommendation. Human confirmation history is inserted into `classification_confirmations`. The combined classification object also carries comparison and review metadata; not every field in that object is stored as a separate `submitted_tickets` column.

**Important distinctions:**
- `matched` means the BART and Gemini primary predictions agree; it does not mean a human has confirmed the category.
- `matched` and `out_of_scope` do not require human review by default. `disagreement`, `review`, and `validation_unavailable` require review.
- The confirmation interface is available to authorized internal users; the endpoint supports both Support Team and Supervisor roles.
- The category configuration is managed by Supervisors, while the active category list is available to the internal ticket-review workflow.

#### 7.5.4 Feature 3.3 — Sentiment analysis

**Purpose:** Analyse ticket text using the configured multilingual sentiment model, identify clause-level sentiment where possible, and persist the result for internal ticket review and dashboard analytics. Sentiment is an independent analysis signal; it does not determine ticket priority.

**Diagram 5A — Sentiment Analysis Processing Architecture**

The same ticket description is first evaluated as a whole. spaCy then parses the description and extracts independent clauses; the sentiment model evaluates those clauses individually. The final label is based on the clause labels when clauses are available, while the reported confidence score remains the whole-ticket model score.

```mermaid
flowchart TB
    A(["Ticket Description"])
    A --> B["Horizon Multilingual Sentiment Model<br/>Whole-ticket prediction"]
    B --> C["spaCy NLP Parser<br/>en_core_web_sm"]
    C --> D["Sentence and Dependency Analysis"]
    D --> E["Extract Independent Clauses<br/>ROOT + conj / advcl / parataxis"]
    E --> F{"Were valid clauses extracted?"}

    F -->|"Yes"| G["Process Each Extracted Clause"]
    G --> H["Horizon Multilingual Sentiment Model<br/>Clause-level predictions"]
    H --> I["Collect Clause Sentiment Labels"]
    I --> J{"Do clause labels differ?"}
    J -->|"Yes"| K["Final Sentiment: Mixed"]
    J -->|"No"| L["Final Sentiment: Shared Clause Label"]

    F -->|"No"| M["Use Whole-ticket Sentiment"]

    K --> N["Build Final Sentiment Result"]
    L --> N
    M --> N

    N --> O["Sentiment Label<br/>Whole-ticket Confidence Score<br/>Overall Prediction<br/>Clause Results<br/>Model Name"]
    O --> P(["Sentiment Analysis Complete"])
```

**Processing details:**
- The configured model is `Horizon-Labs/multilingual-sentiment-small`, loaded lazily through a Hugging Face Transformers text-classification pipeline and executed on CPU.
- The whole-ticket prediction is generated before spaCy clause extraction. The model input is trimmed and truncated to a maximum of 512 tokens.
- spaCy uses `en_core_web_sm` and dependency relations to identify independent clauses. Each extracted clause is evaluated by the same sentiment model.
- If clause labels differ, the final sentiment is `Mixed`; if they agree, their shared label is used. If no clauses are extracted, the whole-ticket label is used.
- The returned score is the whole-ticket prediction score, including when the final label is `Mixed`. Clause-level scores are included separately in the clause results.

**Diagram 5B — Sentiment Analysis Integration and Persistence**

This diagram shows the common ticket-processing path after AI analysis has been triggered. It applies to both newly submitted tickets processed immediately and existing tickets sent for analysis; the diagram intentionally focuses on their shared processing sequence rather than duplicating the entry paths.

```mermaid
flowchart TB
    A(["Ticket AI Analysis Triggered"])
    A --> B["Retrieve Ticket Description"]
    B --> C["Run Classification and Priority Analysis"]
    C --> D["Run Sentiment Analysis"]
    D --> E{"Sentiment Analysis Successful?"}

    E -->|"Yes"| F["Extract Sentiment Label<br/>and Whole-ticket Score"]
    E -->|"No"| G["Log Error<br/>Add Sentiment Unavailable Warning"]

    F --> H[("PostgreSQL<br/>submitted_tickets<br/>sentiment + sentiment_score")]
    G --> I["Continue Remaining Processing"]

    H --> J["Determine Analysis Status<br/>from Processing Warnings"]
    I --> J

    J --> K["Prepare Ticket Analysis Response"]
    K --> L(["Analysis Processing Complete"])
```

**Integration details:**
- The ticket service runs sentiment as an independent stage after classification and priority analysis.
- On success, the sentiment label and whole-ticket score are stored in `submitted_tickets.sentiment` and `submitted_tickets.sentiment_score`, and the sentiment result is included in the analysis response.
- If sentiment inference fails, the service logs the exception, adds a sentiment-unavailable warning, and continues the remaining ticket-processing stages. A sentiment failure alone does not discard the ticket.
- The overall analysis status is `partial` when processing warnings exist and `analyzed` when the analysis completes without warnings. Tickets submitted with analysis deferred remain `pending` until analysis is run.
- Existing-ticket analysis follows the same sentiment integration and persistence behaviour.

**Diagram 5C — Sentiment Result Delivery and Presentation**

The ticket API provides the sentiment result to the React application. Ticket Details presents the sentiment label in the internal AI Analysis Overview subject to role-based visibility. The Dashboard uses sentiment values from ticket data for filtering and distribution analytics.

```mermaid
flowchart TB
    A(["Ticket Sentiment Result"])
    A --> B["Ticket API Response"]
    B --> C["React Frontend"]
    C --> D["useTicketAnalysis.js<br/>Receives and Stores Sentiment Result"]
    D --> E["Ticket Details"]
    C --> F["Dashboard<br/>Loads Ticket Sentiment Data"]

    E --> G{"Role-Based Visibility"}
    G -->|"Support Team / Supervisor"| H["AI Analysis Overview<br/>Displays Sentiment Label"]
    G -->|"Client"| I["AI Analysis Section Hidden"]

    F --> J["Sentiment Filter"]
    F --> K["Sentiment Distribution Chart"]
```

**UI and API details:**
- The ticket submission workflow reads the sentiment result from `data.analysis.sentiment` and stores it in frontend state through `useTicketAnalysis.js`.
- Ticket Details displays the ticket's sentiment label in the AI Analysis Overview for Support Team and Supervisor roles. The AI Analysis section is not displayed to Clients.
- The Dashboard reads sentiment values from ticket data and uses them for the sentiment filter and sentiment distribution chart.
- The standalone `POST /api/analyze-sentiment` endpoint is restricted to Support Team and Supervisor roles. The ticket submission UI uses the ticket-processing response rather than calling this standalone endpoint.
- The `SentimentCard` component is not included in this workflow because it is not currently rendered by the active ticket pages.


#### 7.5.5 Feature 3.4 — Automatic ticket priority detection

**Purpose:** Extract evidence-based impact signals from a ticket and apply deterministic rules to calculate its priority. Support Team members and Supervisors can review the signals, correct them when necessary, and confirm the recalculated result.

**Diagram 6A — Priority Detection and Decision Workflow**

The initial priority calculation separates AI-assisted signal extraction from the rule-based priority decision.

```mermaid
flowchart TD
    A["Ticket Description"] --> B["Gemini: Impact Signal Extraction"]

    B --> C["Extract Five Signals"]

    C --> D["Security"]
    C --> E["Scope"]
    C --> F["Severity"]
    C --> G["Business Impact"]
    C --> H["Workaround"]

    D --> I["Signal Validation"]
    E --> I
    F --> I
    G --> I
    H --> I

    I --> J["Deterministic Priority Engine"]

    J --> K{"Evidence Sufficient?"}

    K -->|Yes| L["Calculate Priority"]
    K -->|No| M["Priority: Review"]

    L --> N["Critical / High / Medium / Low"]
    M --> O["Priority Result"]

    N --> O
```

Gemini extracts five signals from evidence explicitly supported by the ticket description: Security, Scope, Severity, Business Impact, and Workaround. The extraction instructions prohibit unsupported assumptions and do not ask Gemini to assign a priority. The validated signals are passed to the deterministic priority engine, which applies the configured rules and produces Critical, High, Medium, Low, or Review. Insufficient evidence results in Review. Sentiment and emotional wording are not inputs to the priority rules.

**Diagram 6B — Priority Review, Confirmation and Persistence**

This workflow shows the division of responsibility between the React interface, FastAPI confirmation endpoint, and PostgreSQL persistence layer.

```mermaid
flowchart TD
    A["Ticket Analysis Completed"] --> B["Open Ticket Details"]

    subgraph UI["React Frontend — Ticket Details"]
        B --> C{"Authorized Review Role?"}
        C -->|Client| D["Priority Review Hidden"]
        C -->|Support Team / Supervisor| E["Display Priority Review"]

        E --> F["Load Extracted or Previously Confirmed Signals"]
        F --> G["Review Five Impact Signals"]
        G --> H{"Modify Signals?"}

        H -->|Yes| I["Edit Signal Values"]
        H -->|No| J["Submit Confirmation"]
        I --> J
    end

    subgraph API["FastAPI — Priority Confirmation"]
        J --> K["POST /api/tickets/{ticket_id}/confirm-priority"]
        K --> L["Validate Role and Ticket Access"]
        L --> M["Recalculate Priority Using Deterministic Engine"]
    end

    subgraph DB["PostgreSQL — Ticket Persistence"]
        M --> N[("Update submitted_tickets")]
        N --> O["Save Confirmed Signals, Priority and Status"]
    end

    O --> P["Return Confirmation Result"]
    P --> Q["Refresh Priority Details in UI"]
```

The priority review controls are displayed to Support Team members and Supervisors after ticket analysis is no longer pending; they are hidden from Clients. The confirmation endpoint independently enforces authorization: Supervisors can confirm priority, while Support Team members can confirm only tickets assigned to them. The backend recalculates priority from the submitted signal values rather than accepting a priority selected by the user.

**Data and API:** The ticket record retains the extracted `priority_signals` and, after human confirmation, the `confirmed_priority_signals`. The confirmation operation updates `priority`, `priority_status`, and `confirmed_priority_signals` in `submitted_tickets`. The API returns the confirmed signals and recalculated result so the Ticket Details interface can update its displayed priority and status.

#### 7.5.6 Feature 3.5 — Automatic support team recommendation

**Purpose:** Recommend a primary support team and, where appropriate, additional teams based on the ticket content, available category context, and configured team responsibilities. The recommendation is advisory; it does not assign the ticket.

```mermaid
flowchart TB
    A["Ticket Description"] --> B["AI Classification"]
    B --> C["Gemini Classification Available?"]

    C -->|Yes| D["Initial Recommendation Context"]
    D --> F["Team Recommendation Engine"]

    B --> G["Human Category Review<br/>(Diagram 4D)"]
    G --> H["Confirmed Categories"]
    H --> F

    F --> I["Gemini + Configured Team Responsibilities"]
    I --> J["Validate Team Recommendations"]
    J -->|Valid| K["Save Recommendation"]
    K --> L[("submitted_tickets.team_recommendation")]

    J -->|Failed| M["Save Confirmation;<br/>Recommendation Unavailable"]
```

**Processing flow:**
- During ticket analysis, the initial recommendation is generated when Gemini classification is available. The recommendation context includes the ticket description and the available Gemini category information.
- Support Team members and Supervisors can review the AI category predictions and confirm the primary and optional secondary categories through the human-review workflow in Diagram 4D.
- After category confirmation, the backend invokes the team recommender again using the confirmed category context. The recommender uses Gemini together with the configured `TEAM_RESPONSIBILITIES` to produce the recommended primary and additional teams with explanations.
- The backend validates the recommendation before saving it in `submitted_tickets.team_recommendation`. If recommendation generation or validation fails after category confirmation, the category confirmation remains saved and the recommendation is reported as unavailable; the ticket is not assigned automatically.

**Presentation and access:** The saved recommendation is presented in the ticket details for authorized internal users. Client-facing ticket details do not expose this internal recommendation. The Supervisor's manual team-assignment control is a separate operation from the AI recommendation.

**Verification note:** A recorded VPN-ticket check showed Infrastructure / DevOps as the recommended primary team and verified that the explanation remained visible after refresh. This is a specific functional check, not evidence that recommendations are correct for every category or issue type.

#### 7.5.7 Feature 3.6 — Similar ticket identification

**Purpose:** Identify relevant existing issues for an analyzed ticket using hybrid semantic and keyword retrieval. The system combines both retrieval methods through Reciprocal Rank Fusion (RRF), then applies a separate evidence check to determine whether resolution guidance can be made available.

```mermaid
flowchart TB
    A["Ticket Description"] --> B["BART Scope Check<br/>and Classification Review Status"]

    B -->|"In Scope and eligible for retrieval"| C["Hybrid Retrieval"]
    B -->|"BART out of scope or<br/>classification requires manual review"| X["Skip Hybrid Retrieval<br/>No Retrieval Results"]

    C --> D["Dense Search<br/>MiniLM + pgvector"]
    C --> E["BM25 Keyword Search"]

    D --> F["RRF Fusion and Ranking"]
    E --> F

    F --> G["Ranked Similar Issues"]
    G --> H{"Dense Score ≥ 0.70<br/>and Source Eligibility Met?"}

    H -->|"Yes"| I["Mark Resolution Guidance Eligible"]
    H -->|"No"| J["Discovery Only<br/>No Resolution Steps"]

    I --> K["Save Similar Ticket Results"]
    J --> K

    K --> L[("submitted_tickets.similar_tickets")]
    L --> M["Display to Support Team / Supervisor"]
    M --> N["Accept or Decline as Guidance"]
```

**Processing workflow:**

1. **Scope check:** BART provides the scope decision before retrieval. Hybrid retrieval proceeds only when the ticket is in scope and its classification state permits retrieval. A BART out-of-scope result, or an unresolved classification disagreement/review state requiring human review, skips hybrid retrieval.
2. **Hybrid candidate retrieval:** For an in-scope ticket, the same description is sent to the Dense and BM25 retrievers. Dense retrieval uses `sentence-transformers/all-MiniLM-L6-v2` embeddings with pgvector cosine similarity. BM25 performs lexical matching over normalized query tokens.
3. **Fusion and ranking:** The two candidate lists are combined using Reciprocal Rank Fusion. The retriever considers a candidate pool of up to 10 results from each method; RRF uses `rrf_k=60` and returns the requested `top_k` results (default 5, accepted range 1–10). RRF determines ranking; it does not decide whether resolution guidance is safe to expose.
4. **Resolution-guidance eligibility:** A Dense similarity score of at least 0.70 is required, along with eligible source metadata. Eligible sources include verified historical resolutions with their source ticket and resolution identifiers, or qualifying curated Draft knowledge-base entries. Candidates without a Dense score, below-threshold candidates, and candidates that fail the source rules remain discovery-only; their resolution steps are removed from the retrieval result.
5. **Persistence and display:** The resulting similar-ticket records are saved in `submitted_tickets.similar_tickets` during ticket analysis. The Similar Issues & Historical Resolutions section is available to Support Team members and Supervisors, not Clients. The current Ticket Details interface displays resolution steps only for verified results; unverified Draft candidates remain hidden there even if the retrieval pipeline marks them guidance-eligible.
6. **Feedback:** Internal users can accept or decline a suggestion as guidance. This records feedback on the recommendation; it does not automatically resolve or change the status of the current ticket.

**API and implementation notes:** The main ticket submission and existing-ticket analysis flows invoke the same retrieval pipeline and store its results with the ticket. The separate `POST /api/knowledge-base/recommend` endpoint also exposes hybrid recommendations and is restricted to Support Team members and Supervisors. Dense similarity and RRF ranking are distinct values and must not be interpreted interchangeably.
#### 7.5.8 Feature 3.7 — Resolution recommendation and feedback

**Purpose:** Present similar-issue results as decision support and allow authorized internal users to record whether a recommendation is useful. Recommendation feedback is separate from the current ticket's resolution workflow: accepting or declining a suggestion does not execute a fix or change the current ticket's status.

```mermaid
flowchart TB
    A["Internal User Opens Ticket Details"] --> B["Load Saved Similar Ticket Results"]
    B --> C["Display Recommendation Cards"]

    C --> D{"Verified and<br/>Guidance Eligible?"}
    D -->|"Yes"| E["Display Resolution Steps"]
    D -->|"No"| F["Hide Resolution Steps<br/>Show Eligibility Message"]

    C --> G["Support Team / Supervisor<br/>Accept or Decline"]
    G --> H["POST Resolution Feedback API"]

    H --> I{"Validate Role, Ticket Access<br/>and Source Reference"}
    I -->|"Invalid"| J["Reject Request"]
    I -->|"Valid"| K["Check Self-Recommendation"]
    K -->|"Same Ticket"| J
    K -->|"Valid Source"| L["Save or Update Feedback"]

    L --> M[("ticket_resolution_feedback")]
    M --> N["Return Saved Decision"]
    N --> O["Update Recommendation Status in UI"]
    O --> P["Reload Saved Decision When Ticket Reopens"]

    P --> Q["Current Ticket Status Remains Unchanged"]
```

**Processing workflow:**

1. **Load and display recommendations:** Ticket Details uses the similar-issue results saved with the ticket in `submitted_tickets.similar_tickets`. The section is shown to Support Team members and Supervisors after ticket analysis; Clients do not see this AI-generated section or its feedback controls.
2. **Apply the display rule:** The interface displays resolution steps only when the result is marked `verified` and `guidance_eligible` is not false. Other candidates can still be shown for issue discovery, but their resolution steps remain hidden with an eligibility message. The backend may mark a qualifying Draft candidate as guidance-eligible, but the current interface still hides its steps because it is not verified.
3. **Record a decision:** An internal user can Accept or Decline each recommendation. The frontend sends the ticket ID, source issue ID, optional source ticket and resolution IDs, and the decision to `POST /api/tickets/{ticket_id}/resolution-feedback`.
4. **Validate access and source:** The endpoint is restricted to Support Team and Supervisor roles. Supervisors can act on any ticket; Support Team members must be assigned to the ticket. The backend rejects a recommendation sourced from the current ticket itself. It also validates that a curated Knowledge Base issue exists, or that a historical ticket resolution is an approved and verified source with matching identifiers.
5. **Persist and reload feedback:** Valid feedback is inserted into `ticket_resolution_feedback`. If a decision already exists for the same ticket and source issue, the existing record is updated rather than creating a duplicate. The response updates the UI immediately; the frontend also loads saved decisions through `GET /api/tickets/{ticket_id}/resolution-feedback` when the ticket is opened again.
6. **Keep ticket lifecycle independent:** The decision records whether the recommendation was accepted or declined as guidance. It does not close, resolve, or otherwise change the current ticket.

**API and data notes:** The feedback endpoints are `GET /api/tickets/{ticket_id}/resolution-feedback` and `POST /api/tickets/{ticket_id}/resolution-feedback`. Role restrictions are enforced by the API; inaccessible ticket records return not-found responses, invalid source references and self-recommendations are rejected, and the feedback record stores the acting user and update timestamp. The feedback table is `ticket_resolution_feedback`, not the separate team-recommendation feedback data.
#### 7.5.9 Feature 3.8 — Ticket summary generation

**Purpose:** Generate a concise, factual summary of the original ticket for internal support review. The summary is decision-support information; it is not a diagnosis, a verified root cause, or confirmation that the issue is resolved.

```mermaid
flowchart TB
    A["New Ticket Submission"] --> C["Ticket Analysis"]
    B["Existing Ticket Analysis"] --> C

    C --> D["Prepare Summarization Input"]

    E["Original Ticket Description<br/>(Only factual source)"] --> D
    F["Classification Context<br/>(Auxiliary information only)"] --> D

    D --> G["Gemini Ticket Summarizer"]
    G --> H["Generate 2–3 Sentence<br/>Factual Summary"]

    H --> I{"Non-empty Summary Returned?"}

    I -->|"Yes"| J["Save Generated Summary"]
    I -->|"No / Error"| K["Add Summary Unavailable Warning"]

    J --> L[("submitted_tickets.ticket_summary")]
    L --> M["Return Summary in<br/>Ticket Analysis Response"]

    K --> N["Continue Ticket Processing<br/>with Summary Unavailable"]

    M --> O{"Internal User?"}
    N --> P["Return Analysis Result<br/>with Summary Unavailable"]

    O -->|"Yes: Support Team / Supervisor"| Q["Display Saved Summary<br/>in Ticket Details"]
    O -->|"No: Client"| R["Summary Not Displayed"]

    P --> O
```

**Processing workflow:**

1. **Entry points:** New ticket submission and existing-ticket analysis both invoke the same summarization stage through the ticket service.
2. **Input preparation:** The original ticket description is the sole factual source. Primary/secondary categories and identified issues may be included as auxiliary context, but the summarizer is explicitly instructed not to treat those fields as verified facts or use them to introduce details absent from the original description.
3. **Summary generation:** Gemini is prompted to produce 2–3 concise sentences covering only facts stated in the ticket. The prompt prohibits invented root causes, diagnoses, severity, urgency, business impact, affected users, technical details, attempted fixes, and recommendations. Uncertainty in the original ticket must be preserved.
4. **Output handling:** The implementation checks that the model returned non-empty text. There is no separate post-generation factual-consistency validator; factual grounding is enforced through the prompt instructions.
5. **Persistence and response:** A generated summary is saved in `submitted_tickets.ticket_summary` and returned within the ticket analysis result.
6. **Failure handling:** If summarization fails or returns an empty result, the ticket service adds a summary-unavailable warning and continues the remaining ticket-processing and persistence workflow. No warning text is written into the summary column; the summary remains unavailable.
7. **Display and access:** Ticket Details displays the saved summary in the internal AI-analysis section for Support Team members and Supervisors after analysis is no longer pending. Clients do not receive this internal summary section.

**API and data notes:** The main submission and existing-ticket analysis flows generate and persist the summary through the ticket service. The separate `POST /api/summarize-ticket` endpoint supports standalone summarization and is restricted to Support Team and Supervisor roles; it returns the generated summary directly rather than performing the ticket-service persistence workflow described above. The persisted ticket field is `ticket_summary` in `submitted_tickets`.

#### 7.5.10 Feature 3.9 — Dashboard and analytics

**Purpose:** Provide role-appropriate ticket visibility and, for internal users, an analytics overview calculated from the tickets they are authorized to retrieve. The dashboard does not use a separate analytics endpoint: it loads ticket records through the existing ticket-list API and derives its metrics and visualizations in the React frontend.

```mermaid
flowchart TB
    A["Authenticated User Opens Dashboard"] --> B{"User Role"}

    B -->|"Supervisor"| C["Retrieve All Tickets"]
    B -->|"Support Team"| D["Retrieve Client-Owned Tickets<br/>and Tickets Assigned to User"]
    B -->|"Client"| E["Retrieve Own Tickets"]

    C --> F["GET /api/tickets"]
    D --> F
    E --> F

    F --> G["Apply Backend Role-Based Data Scope"]
    G --> H["Return Paginated Ticket Records<br/>(100 per request)"]
    H --> I["React Loads All Accessible Pages"]

    I --> J{"User Role"}

    J -->|"Client"| K["Display My Tickets<br/>Status and Submission Details"]

    J -->|"Supervisor / Support Team"| L["Dashboard Analytics"]

    L --> M["Search and Apply Filters<br/>Category, Priority, Sentiment,<br/>Team and Status"]
    M --> N["Calculate Filtered Metrics<br/>and Ticket Distributions"]

    N --> O["Render KPI Cards and Charts"]
    O --> P["Category, Priority, Sentiment<br/>and Status Distributions"]
    O --> Q["Team Workload and<br/>Repeated Ticket Titles"]
    O --> R["Daily Submission Trend<br/>and Resolution Rate"]

    N --> S["Display Recent Matching Tickets<br/>(Up to Five)"]

    S --> T["Open Ticket Details"]
    K --> T
```

**Role-based retrieval and API:**

- The frontend calls `GET /api/tickets` with pagination parameters. The `useTickets` hook requests records in pages of 100 and continues until the API-reported total has been retrieved.
- The backend applies the role scope in the ticket-list database query:
  - **Supervisor:** retrieves all submitted tickets.
  - **Support Team:** retrieves client-owned tickets and tickets assigned to the signed-in support user.
  - **Client:** retrieves only tickets whose `client_id` matches the signed-in user. The API also limits the returned client record fields to the client-facing ticket information.
- There is no dedicated dashboard aggregation endpoint or server-side chart calculation. The dashboard uses the records returned by the ticket-list API.

**Frontend analytics and filtering:**

- Internal users receive KPI cards for Total Tickets, Open, In Progress and Resolved, plus the Resolution Rate.
- Donut charts show category, priority, sentiment and ticket-status distributions. Additional charts show team workload, repeated ticket titles and daily ticket-submission trends.
- Search matches ticket ID, title, customer name, customer email and status. The category, priority, sentiment, team and status filters can be combined. These filters are applied in React to the already retrieved, role-scoped ticket collection; clearing filters restores that collection.
- Category reporting uses the confirmed primary category when available, otherwise Gemini's prediction, then BART's prediction; records without a category are grouped as Unclassified. Missing priority is grouped as Needs Review, and missing sentiment as Not analyzed.
- Team workload is grouped by the recommended primary team, falling back to a Primary entry in the recommended-team list, or Unassigned. It represents the recommended team, not necessarily the ticket's actual assigned support user.
- Repeated ticket titles are exact case-insensitive title matches, not semantic issue grouping. Submission trends count tickets by their recorded creation date.
- Resolution Rate counts tickets with status Resolved or Closed divided by the filtered ticket count. The dashboard also displays up to five recent tickets from the filtered collection and allows an authorized user to open ticket details.

**Client dashboard:** Clients do not receive the internal analytics view. They see their own support requests, including ticket ID, title, status and submission date, with an option to open a ticket or submit a new request.

**Empty and loading states:** The dashboard displays loading indicators while ticket records are being retrieved. If no tickets match the current search and filters, it displays an empty state and offers Clear filters when filters are active.
#### 7.5.11 Feature 3.10 — Bulk ticket processing

**Purpose:** Allow the Support Team to submit multiple support tickets through a CSV file, process each row independently through the existing ticket-analysis pipeline, and review or export the resulting batch. Supervisors can view batch history, details and exports. Clients do not have access to the Bulk Upload workspace.

```mermaid
flowchart TB
    A["Authenticated User Opens Bulk Upload"] --> B{"User Role"}

    B -->|"Client"| C["Bulk Upload Not Available"]
    B -->|"Supervisor"| H["View All Batch History"]
    B -->|"Support Team"| D["Select CSV File"]

    D --> E["Frontend File Checks<br/>CSV Extension and 5 MB Limit"]
    E --> F["POST /api/tickets/bulk-upload"]
    F --> G["Backend Upload Authorization<br/>Support Team Only"]
    G --> I["Validate CSV Structure<br/>UTF-8, Required Columns,<br/>1–100 Data Rows"]

    I --> J["Create Upload Batch<br/>Status: Processing"]
    J --> K["Process CSV Rows Individually"]

    K --> L{"Row Valid?"}
    L -->|"No"| M["Record Row Failure"]
    L -->|"Yes"| N{"Duplicate Ticket?"}

    N -->|"Yes"| O["Skip Duplicate Row"]
    N -->|"No"| P["Shared Ticket Processing Service<br/>Full AI Analysis"]

    P --> Q["Save Ticket with<br/>Batch ID and CSV Row Number"]
    Q --> R["Record Successful Row"]

    M --> S{"More Rows?"}
    O --> S
    R --> S

    S -->|"Yes"| K
    S -->|"No"| T["Update Batch Counts<br/>Successful, Failed, Skipped"]

    T --> U["Set Final Batch Status<br/>Completed / Partial / Failed"]
    U --> V["Refresh Upload History"]

    H --> W["Open Authorized Batch"]
    V --> W
    W --> X["View Batch Details<br/>and Created Tickets"]

    X --> Y["Open Ticket for Review"]
    Y --> Z["Return to Same Batch"]

    X --> AA["Export Analysed Batch CSV"]
    AA --> AB["Verify Batch Access<br/>and Download CSV"]
```

**Upload access and validation:**

- The Bulk Upload navigation is available to Support Team and Supervisor roles, but the upload endpoint `POST /api/tickets/bulk-upload` explicitly requires the Support Team role. A Supervisor can inspect batches but cannot submit a CSV through this endpoint. Clients do not receive the Bulk Upload navigation.
- The frontend checks the `.csv` extension and the 5 MB file-size limit. The backend independently validates the file extension, size, UTF-8 encoding, header row, required columns and data-row count.
- Required columns are `title`, `description`, `customer_name` and `customer_email`. A file must contain at least one data row and no more than 100.

**Row processing and batch tracking:**

- After file-level validation, the backend creates an `upload_batches` record with the filename, uploader, total row count and initial `processing` status.
- Each data row is validated against the ticket submission schema. Duplicate detection checks both repeated rows within the current CSV and identical tickets already stored in `submitted_tickets`, using the normalized title, description and customer email.
- Invalid rows are recorded as failed; duplicate rows are recorded as skipped. Each remaining row is passed to the shared `process_ticket()` service with `submission_source="csv"`, the batch ID, original CSV row number and the uploader as the assigned support user. The normal ticket analysis pipeline runs for each accepted row.
- Successfully processed tickets retain their `upload_batch_id` and `source_row_number`. The batch record is updated with successful, failed and skipped counts and a completion timestamp.
- Final batch status is `completed` when there are no failed rows, `partial` when failures occur alongside at least one successful or skipped row, and `failed` when all rows fail without any successful or skipped rows. Therefore, a batch with skipped duplicates and no failures can still be marked completed.

**Batch history, details and export:**

- `GET /api/tickets/batches` returns paginated batch history. Supervisors can view all batches; Support Team users can view batches they uploaded, with a fallback scope for legacy batches without an uploader when they have an assigned ticket in that batch.
- `GET /api/tickets/batches/{batch_id}` returns the authorized batch record and its stored tickets, ordered by original CSV row number. Batch access is checked by the backend; Support Team ticket rows are further restricted to tickets assigned to the requesting user.
- The frontend displays batch totals, classification-review status, priority-review status and ticket status. A user can open a created ticket for review and return to the selected batch context.
- `GET /api/tickets/batches/{batch_id}/export` checks batch access again and streams a CSV containing ticket details and available analysis fields, including BART, Gemini and confirmed categories, priority signals, priority, sentiment, summary, team recommendation, similar tickets and accepted resolutions. The five extracted priority signals are exported as separate columns.
- Failed and skipped rows are represented in the immediate upload results; batch details list successfully stored tickets associated with the batch.

**Relevant API routes:** `POST /api/tickets/bulk-upload`, `GET /api/tickets/batches`, `GET /api/tickets/batches/{batch_id}` and `GET /api/tickets/batches/{batch_id}/export`.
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
- Continue strengthening and expanding role-based authorization tests, audit logging, encrypted transport, and managed secret storage before exposing the system beyond a trusted development environment. Role-specific navigation and backend authorization already exist; frontend visibility alone must never be treated as the access-control boundary.
- Establish load, resilience, and recovery tests before production rollout.

---

## Appendix A — Related project documentation

- [Testing and Evaluation Report](TESTING_AND_EVALUATION_REPORT.md) — AI/ML component evaluation, metrics, limitations, and software test evidence.
- [Project repository](https://github.com/mayuri-gaikwad5/Support-Ticket-Intelligence) — implementation source and supporting project artefacts.

## Appendix B — Document accuracy note

This document describes the implementation and test evidence available in the repository at the time of writing. Where a physical schema detail, environment variable name, or production deployment setting is not established by the inspected source, it is intentionally described at the logical/configuration level rather than invented. Keep this document synchronized with code changes and database migrations.
