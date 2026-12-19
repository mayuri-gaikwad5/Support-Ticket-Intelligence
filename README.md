# SupportIQ — AI-Powered Support Ticket Intelligence

SupportIQ is an AI-assisted support-ticket analysis and decision-support application. It helps support operators review incoming tickets by combining machine-learning models, generative AI, deterministic business rules, semantic knowledge-base retrieval, and human confirmation.

The system provides analysis and recommendations; it does not autonomously resolve tickets or replace support-agent decisions.

## Capabilities

- **Ticket management:** submit tickets, browse ticket records, view details, update status, and record accepted resolutions.
- **Category analysis:** compare BART zero-shot classification with Gemini classification and record a human-confirmed category.
- **Sentiment analysis:** analyse ticket language independently of operational priority.
- **Priority assessment:** extract security, scope, severity, business-impact, and workaround signals with Gemini, then assign priority through deterministic Python rules. Unclear or conflicting evidence can be sent for review.
- **Ticket summarisation:** generate a concise ticket summary with Gemini.
- **Knowledge-base retrieval:** create sentence embeddings and retrieve similar knowledge-base records using PostgreSQL with pgvector.
- **Team recommendation:** recommend a responsible support team using ticket context and configured team responsibilities.
- **Human review:** confirm category and priority information rather than treating model output as final.
- **CSV bulk processing:** validate and process ticket rows, retain batch-level results, inspect batch details, and export batch data.
- **Evaluation and testing:** maintain automated backend/API tests and separate model-evaluation reports.

## Architecture overview

The application is organised into presentation, API, application-orchestration, AI/ML, and data layers. The ticket service coordinates the analysis stages and persistence; individual AI modules do not write ticket records directly.

```mermaid
flowchart LR
    OP["Support operator"]
    subgraph UI["1. Presentation"]
        FE["React 19 + Vite"]
        REVIEW["Ticket views, analysis results<br/>and human confirmation"]
        FE --> REVIEW
    end
    subgraph API["2. API"]
        FAST["FastAPI application"]
        ROUTES["Central API router<br/>validation and route handling"]
        FAST --> ROUTES
    end
    subgraph APP["3. Application orchestration"]
        SVC["Ticket service"]
        STORE["Result assembly, warnings<br/>and persistence coordination"]
        SVC --> STORE
    end
    subgraph AI["4. AI / ML processing"]
        KB["Knowledge-base pipeline<br/>BART + Gemini classification<br/>embedding retrieval + team recommendation"]
        PRI["Gemini priority-signal extraction"]
        RULES["Deterministic priority rules"]
        SENT["Sentiment analysis"]
        SUM["Gemini ticket summary"]
        PRI --> RULES
    end
    subgraph DATA["5. Data"]
        PG[("PostgreSQL")]
        VEC["pgvector<br/>knowledge-base embeddings"]
        PG --- VEC
    end
    GEM["External Google Gemini API"]

    OP --> FE
    REVIEW <-->|"HTTP / JSON / CSV"| FAST
    ROUTES --> SVC
    STORE --> KB
    STORE --> PRI
    STORE --> SENT
    STORE --> SUM
    RULES --> STORE
    KB <-->|"Knowledge-base query"| VEC
    STORE -->|"Save ticket and analysis"| PG
    KB <--> GEM
    PRI <--> GEM
    SUM <--> GEM
    FE -->|"Review / confirmation actions"| ROUTES
```

**Ticket-processing sequence:** the API validates a submission and passes it to the ticket service. The service runs the knowledge-base pipeline (classification, retrieval, and—when classification evidence permits—team recommendation), priority-signal extraction followed by deterministic priority assignment, sentiment analysis, and summarisation. It collects stage-level warnings, saves the ticket and available analysis results, and returns the result to the frontend. A failed analysis stage can produce a partial analysis; a failed database save prevents the submission from being reported as successful.

**External boundary:** Gemini is an external service used for selected language tasks. BART classification, sentence-embedding generation, sentiment analysis, and priority-rule evaluation run through Python-side modules. Knowledge-base vector similarity is performed in PostgreSQL using pgvector.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite 7, Recharts |
| Backend | Python 3.12.3, FastAPI, Uvicorn, Pydantic |
| Relational and vector data | PostgreSQL 19, pgvector 1.0.0 |
| PostgreSQL access | psycopg |
| Generative AI | Google Gemini through `google-genai` |
| Zero-shot classification | Hugging Face Transformers, `facebook/bart-large-mnli` |
| Sentiment model | `Horizon-Labs/multilingual-sentiment-small` |
| Embeddings | Sentence Transformers, `sentence-transformers/all-MiniLM-L6-v2` |
| Tests | pytest and API test clients |

## Repository structure

| Directory | Responsibility |
|---|---|
| `backend/app/` | FastAPI application, route modules, ticket service, schemas, and supporting backend code |
| `ai_engine/` | Classification, knowledge-base pipeline, embeddings/retrieval, priority, sentiment, summarisation, team recommendation, and database connection modules |
| `frontend/` | React user interface and Vite configuration |
| `database/` | Database setup and SQL assets |
| `data/` | Source, processed, and evaluation datasets |
| `tests/` | Automated backend and API tests |
| `notebooks/` | Dataset exploration and experiments |
| `docs/` | Architecture, implementation, API, testing, and model-evaluation documentation |
| `config/` | Project configuration assets |

## Documentation

- [Solution Architecture and Technical Design](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md)
- [Project Technical Documentation](docs/PROJECT_TECHNICAL_DOCUMENTATION.md)
- [AI Tools Utilization and Justification Report](docs/AI_TOOLS_UTILIZATION_AND_JUSTIFICATION_REPORT.md)
- [Testing and Evaluation Report](docs/TESTING_AND_EVALUATION_REPORT.md)
- [API Documentation](docs/api_documentation.md)
- [Dataset preprocessing report](docs/dataset_analysis/preprocessing_report.md)
- [Retrieval model evaluation](docs/dataset_analysis/retrieval_model_evaluation.md)
- [Sentiment model evaluation](docs/sentiment_analysis/sentiment_model_evaluation.md)

Evaluation results must be read with their dataset sizes, labelling methods, and limitations. Synthetic-set performance and model agreement are not guarantees of production accuracy.

## Local development

### Prerequisites

- Python 3.12
- Node.js 20 (the project was developed with Node.js 20.19.6)
- npm
- PostgreSQL with the pgvector extension
- A Google Gemini API key for Gemini-dependent features

### 1. Clone the repository

```powershell
git clone https://github.com/mayuri-gaikwad5/Support-Ticket-Intelligence.git
cd Support-Ticket-Intelligence
```

### 2. Create and activate the Python environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

**Dependency status:** `requirements.txt` is still being reconciled with the imports used by the active application. It contains duplicate entries and has not yet been verified as a complete, reproducible installation manifest. A clean environment may require additional packages; do not treat a successful install from this file alone as proof that every feature is ready to run.

### 3. Configure environment variables

Copy the example file:

```powershell
Copy-Item .env.example .env
```

Set your Gemini key in the local `.env` file:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL_NAME=gemini-3.5-flash-lite
```

The active PostgreSQL connection code reads these variables:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=your_database_name
DB_USER=your_database_user
DB_PASSWORD=your_database_password
```

**Configuration note:** the current `.env.example` documents `DATABASE_URL`, while the active ticket/database connection modules read the five `DB_*` variables shown above. Add the required values to your local `.env`; do not commit credentials. The environment template needs a separate consistency update.

Ensure the target PostgreSQL database has the required schema and pgvector extension before starting the backend. The embedding model is currently named in the retrieval module as `sentence-transformers/all-MiniLM-L6-v2`.

### 4. Start the backend

From the repository root, with the virtual environment activated:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

- API base URL: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

### 5. Start the frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server runs at http://localhost:5173. The current FastAPI CORS configuration permits this local origin.

## API areas

The API router groups endpoints for:

- Ticket classification and sentiment analysis
- Priority analysis and priority confirmation
- Knowledge-base recommendations and feedback
- Ticket summarisation
- Ticket submission, listing, detail retrieval, status updates, and accepted resolutions
- Classification confirmation
- CSV bulk upload, batch history, batch details, and export

For exact methods, paths, request schemas, and response fields, see the [API documentation](docs/api_documentation.md) and the running Swagger UI. The Markdown API reference is being aligned with the active route implementation.

## Tests

Run the automated test suite from the repository root:

```powershell
pytest tests
```

Software tests verify implemented code paths and API behaviour. They do not establish model quality. Model evaluation datasets, metrics, and limitations are reported separately in the [Testing and Evaluation Report](docs/TESTING_AND_EVALUATION_REPORT.md) and the supporting evaluation documents.

## Data handling and limitations

- Keep `.env`, API keys, passwords, and database credentials out of version control.
- Treat customer names, email addresses, ticket descriptions, and CSV exports as sensitive operational data.
- Preserve original source datasets; store derived and evaluation data in the designated project locations.
- Similarity scores are retrieval signals, not calibrated probabilities or proof that two tickets share a root cause.
- Sentiment is not used to determine priority.
- Model outputs can be incomplete or incorrect. Human review remains important, especially for classification disagreements, uncertain priority, and resolution decisions.
- Gemini-dependent features require network access, valid credentials, and external API availability.
- The current CORS setting is for local development, not a production deployment configuration.
- A verified cloud deployment, high-availability setup, and production-scale performance guarantees are not claimed.

## Project status

SupportIQ contains implemented ticket-management, AI-assisted analysis, knowledge-base retrieval, human-confirmation, and CSV batch workflows. Its architecture and measured model results are documented in the linked technical reports. Known setup-manifest and documentation inconsistencies are identified above and remain separate follow-up tasks.
