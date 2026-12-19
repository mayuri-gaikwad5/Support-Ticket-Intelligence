# SupportIQ — AI-Powered Support Ticket Intelligence

SupportIQ is an AI-assisted support-ticket analysis and decision-support application. It helps support operators understand incoming tickets by combining machine-learning models, generative AI, deterministic business rules, semantic knowledge-base retrieval, and human review.

The application is built with **React 19**, **FastAPI**, **PostgreSQL**, and **pgvector**. AI outputs are recommendations for human operators; the system does not autonomously resolve tickets or replace human approval.

## Project capabilities

- **Ticket management:** submit tickets, view ticket details, and update ticket status.
- **Category classification:** compare BART zero-shot classification with Gemini-generated category predictions and record human-confirmed categories.
- **Sentiment analysis:** predict positive, neutral, or negative sentiment independently of ticket priority.
- **Priority assessment:** use Gemini to extract security, scope, severity, business-impact, and workaround signals; apply deterministic Python rules to assign Low, Medium, High, Critical, or Review.
- **Human review:** confirm classification and priority signals through dedicated API workflows.
- **Ticket summarization:** generate concise summaries with Gemini.
- **Knowledge-base retrieval:** create sentence embeddings and search similar knowledge-base records through PostgreSQL/pgvector.
- **Team recommendation:** suggest a responsible team using Gemini and configured team responsibilities.
- **CSV bulk upload:** validate and process ticket rows, track upload batches, inspect batch results, and export batch data.
- **Testing and evaluation:** maintain backend/API tests and separate AI/ML evaluation evidence.

## Architecture

```text
React 19 + Vite frontend
          |
          | HTTP / JSON / CSV
          v
FastAPI application and API router
          |
          v
Ticket service and application orchestration
          |
          +---- AI/ML modules
          |       +-- BART + Gemini classification
          |       +-- Sentiment model
          |       +-- Gemini priority-signal extraction
          |       +-- Deterministic priority rules
          |       +-- Gemini summarization and team recommendation
          |       +-- Sentence Transformer embeddings and retrieval
          |
          +---- PostgreSQL 19 + pgvector
                  +-- Submitted tickets and analysis
                  +-- Human confirmations and upload batches
                  +-- Knowledge-base records and embeddings

Gemini-dependent tasks communicate with the external Google Gemini API.
```

### Main technology stack

| Area | Technology |
|---|---|
| Frontend | React 19, Vite 7, Recharts |
| Backend | Python 3.12.3, FastAPI, Uvicorn, Pydantic |
| Relational database | PostgreSQL 19 |
| Vector search | pgvector 1.0.0 |
| Generative AI | Google Gemini through `google-genai` |
| Zero-shot classification | Hugging Face Transformers, `facebook/bart-large-mnli` |
| Sentiment | `Horizon-Labs/multilingual-sentiment-small` |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` |
| Testing | pytest and API test clients |

## Repository structure

| Path | Purpose |
|---|---|
| `backend/app/` | FastAPI application, API routes, services, schemas, models, and database integration |
| `ai_engine/` | Classification, sentiment, priority, embeddings, retrieval, summarization, team recommendation, and evaluation modules |
| `frontend/` | React application and Vite configuration |
| `database/` | Database initialization and SQL assets |
| `data/` | Dataset and evaluation data |
| `tests/` | Automated backend and API tests |
| `notebooks/` | Dataset exploration and experiments |
| `docs/` | Technical design, AI-tool justification, testing/evaluation, API, and supporting reports |
| `config/` | Project configuration assets |

## Documentation

- [Solution Architecture and Technical Design](docs/SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md)
- [AI Tools Utilization and Justification Report](docs/AI_TOOLS_UTILIZATION_AND_JUSTIFICATION_REPORT.md)
- [Testing and Evaluation Report](docs/TESTING_AND_EVALUATION_REPORT.md)
- [API Documentation](docs/api_documentation.md)
- [Project Technical Documentation](docs/PROJECT_TECHNICAL_DOCUMENTATION.md)

The reports describe the implementation and the evaluation evidence available at the time they were prepared. Synthetic-dataset results and small manual reviews should not be interpreted as guaranteed production performance.

## Local development setup

### Prerequisites

- Python 3.12.3
- Node.js 20.19.6 or a compatible Node.js 20 release
- npm
- PostgreSQL with the pgvector extension installed
- A Google Gemini API key for Gemini-dependent features

### 1. Clone the repository

```powershell
git clone https://github.com/mayuri-gaikwad5/Support-Ticket-Intelligence.git
cd Support-Ticket-Intelligence
```

### 2. Configure Python environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

**Dependency note:** the current `requirements.txt` contains duplicate entries and does not yet provide a complete, verified dependency lock for every application module. In particular, confirm that the Google GenAI SDK and any other imports used by the active backend are installed before running the application. Dependency-manifest cleanup is tracked separately from this README update.

### 3. Configure environment variables

Copy the example file:

```powershell
Copy-Item .env.example .env
```

Set the Gemini API key and model name in `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL_NAME=gemini-3.5-flash-lite
```

**Database configuration note:** the current database connection module reads `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`. The checked-in `.env.example` currently shows `DATABASE_URL` instead. Add the five `DB_*` settings to your local `.env` using your PostgreSQL database credentials; do not commit real credentials. The environment template and database configuration need a follow-up consistency correction.

The embedding model is configured through the AI-engine settings used by the application. Review the technical design and configuration code before overriding model paths or names.

### 4. Start the backend

From the repository root, with the virtual environment activated:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URLs:

- API base: `http://127.0.0.1:8000`
- Interactive Swagger documentation: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

### 5. Start the frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server is configured for `http://localhost:5173`. The backend CORS configuration currently allows this local origin.

## Running tests

From the repository root, with the Python virtual environment activated:

```powershell
pytest tests
```

The test suite includes backend and API tests. AI/ML model-quality evaluation is documented separately in [Testing and Evaluation](docs/TESTING_AND_EVALUATION_REPORT.md); passing software tests do not establish model accuracy or recommendation quality.

## Data and security notes

- Keep `.env` and all API keys, passwords, and database credentials out of version control.
- Treat customer names, email addresses, ticket descriptions, and exports as sensitive operational data.
- Preserve original source datasets. Use the project's designated processed/interim/evaluation locations for derived data.
- Do not interpret model scores as calibrated probabilities unless calibration has been separately established.
- Keep human review in the workflow for uncertain or consequential model outputs.

## Current limitations

- Gemini-dependent features require an available external API and valid credentials.
- Model quality varies by task; the evaluation report documents weak areas and small-sample limitations, including priority-signal extraction, priority assignment, retrieval, and team recommendation.
- The current local CORS configuration is not a production deployment configuration.
- A verified cloud deployment, high-availability topology, and production-scale performance guarantees are outside the currently documented implementation scope.

## Project status

SupportIQ is an implemented internship project with ticket workflows, AI-assisted analysis, knowledge-base retrieval, human confirmation, CSV batch processing, and automated backend/API tests. Refer to the linked technical and evaluation reports for detailed implementation boundaries and measured results.
