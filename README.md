# AI-Powered Support Ticket Intelligence & Resolution Recommendation System

An internship project that analyses customer support tickets and recommends resolutions.

## Architecture Layers

| Layer | Directory | Description |
|-------|-----------|-------------|
| Frontend | `frontend/` | React + Vite UI organised by feature (tickets, analysis, similar tickets, bulk upload, dashboard) |
| Backend | `backend/app/` | FastAPI app: `api` (routes) -> `services` (business logic) -> `repositories` (DB access); plus `models`, `schemas`, `core` |
| AI Engine | `ai_engine/` | Independent Python modules: data, classification, sentiment, priority, team recommendation, embeddings, retrieval, resolution, summarization, evaluation |
| Data | `data/` | `raw/` (original datasets), `interim/`, `processed/` |
| Database | `database/` | Initialisation SQL and migrations |
| Tests | `tests/` | Unit, integration and evaluation tests |
| Notebooks | `notebooks/` | Dataset exploration |
| Docs | `docs/` | Requirements, architecture, dataset analysis, evaluation |
| Scripts | `scripts/` | Utility scripts |
| Config | `config/` | Project configuration |

## Dataset

Place the original files in `data/raw/dataset_1/`:
`X_train.csv`, `X_test.csv`, `y_train.csv`, `y_test.csv`.
Raw data is git-ignored and must never be modified in place.

## Status

Initial project structure only. No application logic has been implemented yet.

## Getting Started (later)

1. Copy `.env.example` to `.env` and fill in values.
2. Create a virtual environment and install `requirements.txt`.
3. Initialise the frontend with Vite inside `frontend/`.