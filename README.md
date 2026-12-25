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

The authoritative architecture diagrams are maintained in the [Solution Architecture and Technical Design](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md). The README links to those diagrams instead of maintaining a duplicate that could become outdated.

- **[Diagram 1 — Overall System Architecture](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#41-high-level-architecture):** system layers, application components, AI/ML modules, data storage, and external services.
- **[Diagram 2 — Detailed Ticket Lifecycle and AI Processing Workflow](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#411-detailed-ticket-lifecycle-and-ai-processing-workflow):** ticket intake, analysis orchestration, human review, knowledge approval, and resolution feedback.
- **[Architecture views](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#46-architecture-views-for-technical-handover):** system context, containers, backend components, database model, and focused operational workflows.
- **[Role-based feature workflows](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#75-role-based-access-model-and-feature-workflows):** implementation-level diagrams and explanations for the application's features.

For the detailed component boundaries, processing decisions, persistence behaviour, and operational limitations, use the linked architecture sections as the source of truth.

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

## Feature implementation guide

The following sequence follows the feature numbering in the Solution Architecture document. Each link opens the corresponding implementation section, including its relevant workflow diagrams, processing details, API interactions, role boundaries, and persistence behaviour.

| Sequence | Feature | Implementation details |
|---:|---|---|
| 3.1 | Support ticket management | [Ticket lifecycle and management](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#752-feature-31-support-ticket-management) |
| 3.2 | Intelligent ticket classification | [Classification and human confirmation](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#753-feature-32-intelligent-ticket-classification) |
| 3.3 | Sentiment analysis | [Sentiment processing and presentation](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#754-feature-33-sentiment-analysis) |
| 3.4 | Automatic ticket priority detection | [Signal extraction and deterministic priority](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#755-feature-34-automatic-ticket-priority-detection) |
| 3.5 | Support team recommendation | [AI-assisted team recommendation](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#756-feature-35-automatic-support-team-recommendation) |
| 3.6 | Similar-ticket identification | [Hybrid similar-ticket retrieval](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#757-feature-36-similar-ticket-identification) |
| 3.7 | Resolution recommendation and feedback | [Resolution guidance and feedback lifecycle](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#758-feature-37-resolution-recommendation-and-feedback) |
| 3.8 | Ticket summary generation | [Summary generation and handling](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#759-feature-38-ticket-summary-generation) |
| 3.9 | Dashboard and analytics | [Role-based dashboard and analytics](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#7510-feature-39-dashboard-and-analytics) |
| 3.10 | Bulk ticket processing | [CSV upload, batch tracking, and export](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md#7511-feature-310-bulk-ticket-processing) |

## Documentation

### Architecture, design, and implementation
- [Solution Architecture and Technical Design](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md) — authoritative architecture diagrams, technology decisions, component design, data model overview, and feature workflows.
- [Database Entity-Relationship Diagram](docs/DATABASE_ERD.md) — database tables, foreign-key constraints, and relationship notes.
- [Authentication, RBAC, and Resolution Workflow](docs/AUTHENTICATION_RBAC_RESOLUTION_WORKFLOW.md) — authentication, role permissions, account management, and resolution lifecycle.
- [Implementation History and Verification Record](docs/IMPLEMENTATION_HISTORY_AND_VERIFICATION_RECORD.md) — implementation milestones and verification history.

### API and AI/ML
- [API Documentation](docs/api_documentation.md) — endpoint methods, paths, request and response details, and error behaviour.
- [AI Tools Utilization and Justification Report](docs/AI_TOOLS_UTILIZATION_AND_JUSTIFICATION_REPORT.md) — AI tools, model choices, responsibilities, and justification.
- [Dataset Preprocessing Report](docs/dataset_analysis/preprocessing_report.md) — dataset preparation and preprocessing.
- [Retrieval Model Evaluation](docs/dataset_analysis/retrieval_model_evaluation.md) — historical retrieval experiment and its evaluation scope.
- [Sentiment Model Evaluation](docs/sentiment_analysis/sentiment_model_evaluation.md) — sentiment model evaluation evidence.

### Testing and evaluation
- [Testing and Evaluation Report](docs/TESTING_AND_EVALUATION_REPORT.md) — consolidated software testing and AI/ML evaluation results, with limitations.
- [End-to-End Testing Plan and Execution Checklist](docs/END_TO_END_TESTING_PLAN_AND_EXECUTION_CHECKLIST.md) — detailed test scenarios, execution status, and outstanding checks.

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

**Dependency verification:** the Python dependency list has been reconciled with the active application modules. In the development environment, all 15 listed packages were present and `python -m pip check` reported no broken requirements. The full backend regression suite most recently completed with 289 passing tests in 4.66 seconds on 25 December 2026; an earlier run recorded 144 passing tests on 19 December 2026. These results verify the development environment; a fresh installation in a clean environment has not been independently validated.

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

The committed `.env.example` uses the same five `DB_*` variables read by the active PostgreSQL connection modules. Copy the template, then provide local database credentials, a unique `JWT_SECRET_KEY` (at least 32 characters), and a valid Gemini API key in `.env`. Never commit the populated file.

Install the spaCy English model required by the application:

```powershell
python -m spacy download en_core_web_sm
```

### 4. Initialize the PostgreSQL database

Use PostgreSQL 19 with the pgvector extension installed for that PostgreSQL instance. The extension must be available on the server before running the schema script.

Create the database (use the same name configured in `.env`):

```powershell
psql -h localhost -p 5432 -U postgres -d postgres -c "CREATE DATABASE support_ticket_intelligence;"
```

Initialize the complete current schema:

```powershell
psql -h localhost -p 5432 -U postgres -d support_ticket_intelligence -v ON_ERROR_STOP=1 -f database/init.sql
```

`database/init.sql` creates the current application tables, indexes, constraints, and the pgvector extension. It was validated by importing it into a clean PostgreSQL 19 database. For a fresh installation, use this complete schema script; do not replay the historical numbered migration scripts on top of it.

### 5. Generate and load the knowledge base

The knowledge-base CSV is included in the repository. The generated embedding file (`knowledge_base_embeddings.npz`) is a local model artifact and is not tracked by Git, so generate it after cloning:

```powershell
python -m ai_engine.knowledge_base.embedding_generator
python -m ai_engine.knowledge_base.migrate
```

The first command downloads `sentence-transformers/all-MiniLM-L6-v2` if it is not already cached, then generates normalized 384-dimensional embeddings. The second command validates the CSV and embedding file and inserts the knowledge-base records into the empty `knowledge_base` table. Both commands require the database connection in `.env`; the initial model download requires internet access.

Run the migration only once against an empty knowledge-base table. It intentionally stops if records already exist, to prevent duplicate inserts.

### 6. Start the backend

From the repository root, with the virtual environment activated:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

- API base URL: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

### 7. Start the frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server runs at http://localhost:5173. The current FastAPI CORS configuration permits this local origin.

## API areas

The API router groups endpoints for:

- Authentication, Support Team account management, and role-based access
- Ticket submission, listing, detail retrieval, status updates, assignment, and accepted resolutions
- Category classification, dynamic classification category management, and human category confirmation
- Sentiment analysis, priority analysis, and priority confirmation
- Knowledge-base recommendations, similar-ticket feedback, and resolution lifecycle operations
- Ticket summarisation and re-running analysis on existing tickets
- CSV bulk upload, batch history, batch details, and export

For exact methods, paths, request schemas, and response fields, see the [API documentation](docs/api_documentation.md) and the running Swagger UI.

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

SupportIQ contains implemented ticket-management, authentication and role-based access, AI-assisted analysis, knowledge-base retrieval, human-confirmation, resolution-feedback, and CSV batch workflows. Its architecture, API behaviour, testing evidence, and measured model results are documented in the linked project reports.
