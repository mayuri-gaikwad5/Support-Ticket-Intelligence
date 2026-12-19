# AI Tools Utilization and Justification

## 1. Purpose

SupportIQ uses a combination of transformer-based models, semantic retrieval, and a generative AI service. Each tool has a defined responsibility. The system does not delegate every decision to one language model: deterministic application logic is used where predictable business rules are required, and human confirmation is retained for uncertain or consequential outputs.

## 2. AI component inventory

| Component | Tool / model | Role in SupportIQ | Why it is used |
|---|---|---|---|
| Initial scope and category prediction | Hugging Face Transformers — `facebook/bart-large-mnli` | Zero-shot scope detection and category scoring | Allows classification against the application's candidate labels without training a new task-specific classifier in this repository |
| Independent category analysis | Google Gemini through Google Gen AI SDK | Structured primary/secondary categories, identified issues, review status | Provides a second analysis perspective and structured issue interpretation; it is compared with BART rather than silently replacing it |
| Knowledge-base semantic retrieval | Sentence Transformers — `sentence-transformers/all-MiniLM-L6-v2` | Converts ticket text and KB query variations into 384-dimensional embeddings | Enables semantic retrieval beyond exact keyword matching while keeping a compact embedding representation |
| Vector similarity search | PostgreSQL with pgvector | Ranks KB query vectors using cosine distance | Keeps KB metadata and vector retrieval in the same persistence system |
| Priority signal extraction | Gemini | Extracts security, scope, severity, business-impact, and workaround signals | Converts free-form ticket descriptions into a structured evidence representation |
| Final priority assignment | Python deterministic rules in `ai_engine/priority/priority_engine.py` | Assigns Critical, High, Medium, Low, or review/unavailable outcomes | Makes the final mapping explicit, inspectable, and testable instead of asking a generative model to select a priority directly |
| Sentiment | `Horizon-Labs/multilingual-sentiment-small` through Transformers | Predicts Positive, Negative, or Neutral | Provides a dedicated text-classification model for ticket tone |
| Ticket summary | Gemini | Produces a concise summary from the ticket and available category/issue context | Uses generative language capability for concise text generation |
| Team recommendation | Gemini | Recommends a primary team and relevant additional teams from the application's allowed team definitions | Uses ticket context and team responsibilities to produce contextual routing suggestions |

## 3. Model and service responsibilities

### 3.1 BART zero-shot classification

Source: `ai_engine/classification/category_classifier.py`.

The application loads `facebook/bart-large-mnli` with the Transformers zero-shot-classification pipeline. The implementation uses CPU inference. It first compares organizational-support and out-of-scope descriptions, then scores candidate support categories for in-scope tickets.

The returned scores are model scores and are not documented as calibrated probabilities. They should not be interpreted as guaranteed confidence values.

### 3.2 Gemini structured analysis and generation

Gemini is accessed through the Google Gen AI SDK. The model name is configurable through `GEMINI_MODEL_NAME`; the code default recorded in the technical documentation is `gemini-3.5-flash-lite`. The API key is supplied through environment configuration and must not be committed.

Gemini is used for distinct tasks:
- independent ticket classification and issue extraction;
- structured priority-signal extraction;
- team recommendation;
- ticket summarization.

The application prompts specify expected output structures and supported values. Returned content is parsed and validated by the relevant Python module before it is used by downstream logic. Gemini availability is external to the application; failures can lead to unavailable or partial analysis.

### 3.3 Sentence embeddings and pgvector

Source: `ai_engine/knowledge_base/embedding_generator.py` and `ai_engine/knowledge_base/retriever.py`.

The embedding model is `sentence-transformers/all-MiniLM-L6-v2`. The embedding pipeline uses 384-dimensional normalized vectors. The retriever embeds the incoming description, queries the PostgreSQL `knowledge_base` table using pgvector cosine distance, and keeps the closest query variation for each canonical issue.

The analysis pipeline uses a similarity threshold of 0.70. This is an application decision threshold, not a calibrated probability. A result above the threshold is a candidate for human verification, not an automatically approved resolution.

### 3.4 Deterministic priority rules

Sources: `ai_engine/priority/gemini_extractor.py` and `ai_engine/priority/priority_engine.py`.

Gemini extracts structured signals. The Python priority engine validates and evaluates those signals with category context. The signals are:
- security;
- affected scope;
- technical severity;
- business impact;
- workaround availability.

Sentiment is deliberately excluded from the priority calculation. A negative or frustrated tone is not, by itself, evidence of a critical business incident. The priority endpoint also supports recalculation from human-confirmed signals.

### 3.5 Sentiment classification

Source: `ai_engine/sentiment/models/horizon_sentiment.py`.

The sentiment wrapper loads `Horizon-Labs/multilingual-sentiment-small` with a Transformers text-classification pipeline on CPU. It strips surrounding whitespace, enables truncation, limits the input to 512 tokens, and returns the predicted label, score, and model identifier.

The sentiment result describes language tone; it does not determine priority.

## 4. Human oversight and reliability controls

| Risk | Application control |
|---|---|
| BART and Gemini disagree | The classification pipeline records a disagreement/review state rather than claiming the models agree |
| Gemini unavailable | Classification validation is marked unavailable; ticket analysis can continue with warnings |
| Unclear priority evidence | Unknown values and review states are supported; the human can confirm or correct impact signals |
| Unsupported team name or malformed response | Team recommendation output is parsed and validated against the application's allowed teams and expected structure |
| Weak semantic match | A candidate below the 0.70 threshold is sent to manual review; even a candidate match requires human verification |
| Summary or analysis stage fails | Ticket processing records a warning and may persist a partial analysis if the database write succeeds |
| Duplicate CSV rows or existing ticket | Bulk processing skips duplicates and reports row-level outcomes |

## 5. Evaluation evidence and limitations

The repository includes a sentiment model evaluation document and a historical retrieval experiment. Their reported measurements are summarized in [Testing and Evaluation](TESTING_AND_EVALUATION.md) and the detailed source reports.

These figures have important limits:
- the sentiment comparison uses a small 30-sample synthetic set; a separate agreement figure is not equivalent to accuracy without verified labels;
- the retrieval comparison evaluates an earlier historical-ticket experiment, not the current Knowledge Base runtime pipeline;
- no benchmark result is claimed here for current classification, priority, team routing, or summarization.

A future evaluation should use representative, human-labelled data, record dataset/model versions, and publish per-class metrics and error analysis.

## 6. Responsible use and security

- Keep Gemini API keys and database credentials in environment variables or a secure secret manager.
- Do not commit `.env`, customer data, or private support-ticket content.
- Treat all generated analysis as decision support rather than an autonomous operational action.
- Require human review for classification disagreement, uncertain priority, and resolution acceptance.
- Do not present similarity scores or transformer output scores as calibrated probabilities unless calibration has been separately measured.
- Record model identifiers, prompt versions, evaluation datasets, and run dates when conducting future experiments.

## 7. Source code references

- `ai_engine/classification/category_classifier.py`
- `ai_engine/classification/gemini_classifier.py`
- `ai_engine/classification/prompt_library.py`
- `ai_engine/knowledge_base/embedding_generator.py`
- `ai_engine/knowledge_base/retriever.py`
- `ai_engine/knowledge_base/pipeline.py`
- `ai_engine/priority/gemini_extractor.py`
- `ai_engine/priority/priority_engine.py`
- `ai_engine/priority/prompt_library.py`
- `ai_engine/sentiment/models/horizon_sentiment.py`
- `ai_engine/summarization/ticket_summarizer.py`
- `ai_engine/team_recommendation/team_recommender.py`
- `backend/app/services/ticket_service.py`
