# Support Ticket Intelligence (SupportIQ)

SupportIQ is an AI-assisted support-ticket analysis and management application. It accepts individual tickets and CSV batches, analyses ticket content, retrieves relevant knowledge-base issues, recommends support teams, and stores ticket records for follow-up.

## Capabilities

- Submit and persist individual support tickets with customer and ticket details.
- Process CSV uploads with validation, duplicate checks, per-row outcomes, and batch history.
- Classify ticket scope and category using BART zero-shot classification and Gemini structured analysis.
- Retrieve semantically relevant knowledge-base issues using MiniLM embeddings and PostgreSQL/pgvector.
- Extract business-impact signals with Gemini and assign priority using deterministic Python rules.
- Analyse sentiment with a transformer model; sentiment does not determine priority.
- Generate ticket summaries and support-team recommendations with Gemini.
- Support human confirmation of categories and priority signals, resolution acceptance, ticket status updates, and recommendation feedback.
- Browse ticket records and dashboard views in the React application.

AI-generated results are decision-support suggestions. Similarity is not proof of a shared root cause, and knowledge-base resolutions require human verification.

## Architecture

The frontend communicates with the FastAPI backend over HTTP/JSON. The backend orchestrates Python AI-engine modules and accesses PostgreSQL through the shared database connection utility. Gemini is called as an external API; BART, MiniLM, and the sentiment transformer are model runtimes loaded by the Python application.

See **[Architecture diagrams](docs/architecture/ARCHITECTURE_DIAGRAMS.md)** for the system context, ticket-processing sequence, classification and human-review flow, retrieval flow, priority flow, logical persistence model, and API routing view.

The implementation-oriented technical description is in [Project Technical Documentation](docs/PROJECT_TECHNICAL_DOCUMENTATION.md).

## Technology stack

| Area | Technologies |
|---|---|
| Frontend | React, Vite, Recharts |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| AI / NLP | Hugging Face Transformers, PyTorch, Sentence Transformers |
| Generative AI | Google Gen AI SDK and Gemini |
| Persistence | PostgreSQL, pgvector, psycopg |
| Data processing | pandas, NumPy |
| Configuration | Environment variables and python-dotenv |

## Repository structure

| Path | Purpose |
|---|---|
| `frontend/` | React application, pages, components, hooks, and API client |
| `backend/app/api/` | FastAPI route registration and endpoint modules |
| `backend/app/services/` | Ticket-analysis orchestration and persistence |
| `backend/app/schemas/` | Pydantic request schemas |
| `ai_engine/classification/` | BART and Gemini classification |
| `ai_engine/knowledge_base/` | Knowledge-base embedding, migration, retrieval, and pipeline |
| `ai_engine/priority/` | Gemini impact-signal extraction and deterministic priority engine |
| `ai_engine/sentiment/` | Sentiment model adapter and inference wrapper |
| `ai_engine/summarization/` | Ticket summary generation |
| `ai_engine/team_recommendation/` | Team recommendation generation |
| `ai_engine/database/` | PostgreSQL connection utility |
| `data/knowledge_base/` | Knowledge-base source data and embedding artifacts |
| `database/migrations/` | Checked-in SQL migrations |
| `docs/` | Technical, API, architecture, dataset, and evaluation documentation |

## Local setup

### Prerequisites

- Python version compatible with the dependencies in `requirements.txt`
- Node.js version compatible with the frontend Vite setup
- PostgreSQL with the pgvector extension
- A Gemini API key for Gemini-backed features

### 1. Configure environment

Create a local `.env` file from `.env.example` and set the required database connection values and Gemini API key. Do not commit `.env` or secret values.

### 2. Install backend dependencies

From the repository root, create and activate a Python virtual environment, then install the project requirements:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Install frontend dependencies

```powershell
cd frontend
npm install
```

### 4. Prepare the database

Create the PostgreSQL database and enable pgvector. Apply the checked-in SQL migrations in `database/migrations/`. The knowledge-base migration utility is `ai_engine/knowledge_base/migrate.py`; review its expected CSV and embedding artifact paths before running it. Ticket and upload-batch tables are also referenced by the application routes, so confirm their DDL in the target database environment before deployment.

### 5. Run the backend

From the repository root:

```powershell
uvicorn backend.app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`. FastAPI Swagger UI is available at `http://127.0.0.1:8000/docs`.

### 6. Run the frontend

From `frontend/`:

```powershell
npm run dev
```

The Vite development server is configured for the local frontend origin `http://localhost:5173`.

## Documentation

- [Architecture diagrams](docs/architecture/ARCHITECTURE_DIAGRAMS.md)
- [Project technical documentation](docs/PROJECT_TECHNICAL_DOCUMENTATION.md)
- [API documentation](docs/api_documentation.md)
- [Sentiment model evaluation](docs/sentiment_analysis/sentiment_model_evaluation.md)
- [Dataset preprocessing report](docs/dataset_analysis/preprocessing_report.md)
- [Historical retrieval experiment](docs/dataset_analysis/retrieval_model_evaluation.md)

## Important implementation notes

- The active semantic retrieval implementation is knowledge-base retrieval through `ai_engine/knowledge_base/`. Historical-ticket retrieval experiments are not the active runtime path.
- The knowledge-base similarity threshold is a decision threshold, not a calibrated probability.
- Priority is based on structured business-impact signals and deterministic rules, not sentiment.
- Gemini-dependent features require valid credentials and network access; the application can return partial analysis when an analysis stage fails.
- Dashboard and list views must be interpreted with their API pagination behavior in mind.

## Security

Never commit API keys, database passwords, customer records, or other sensitive data. Keep secrets in local environment configuration and use appropriately restricted credentials for deployment.
