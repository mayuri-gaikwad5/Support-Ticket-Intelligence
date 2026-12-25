# SupportIQ — AI Tools Utilization and Justification Report

**Project:** Support Ticket Intelligence & Resolution Recommendation System (SupportIQ)  
**Document:** AI Tools Utilization and Justification Report  
**Scope:** Developer-facing AI assistance and AI/ML technologies implemented in the application  
**Repository baseline:** Main branch after integration of dynamic classification, hybrid retrieval, and role-aware workflows  
**Purpose:** Explain which AI tools are used, where they are used, why they were selected, how their outputs are controlled, and how their behaviour is validated.

---

## 1. Purpose and responsible-use statement

SupportIQ uses AI in two distinct ways:

1. **Development assistance:** AI tools used by the developer while analysing requirements, debugging, reviewing implementation approaches, planning tests, interpreting evaluation results, and preparing technical documentation.
2. **Application functionality:** AI/ML models and retrieval algorithms called by SupportIQ at runtime to analyse support tickets and retrieve relevant support knowledge.

These uses must not be confused. A model integrated into SupportIQ is an application dependency; its presence does not prove that the developer used the model provider's consumer chat product as a coding assistant.

AI-generated code, explanations, predictions, summaries, and recommendations are not accepted as proof of correctness. The developer remains responsible for understanding the implementation, checking it against the repository, testing relevant behaviour, and correcting or rejecting inaccurate results. The application also validates model output and retains human decision points for decisions that require confirmation or approval.

## 2. Developer-facing AI tools

### 2.1 ChatGPT (OpenAI)

| Item | Actual use in the SupportIQ project |
|---|---|
| Tool | ChatGPT |
| Role | Development and engineering assistance; not a runtime dependency of the deployed application. |
| Activities supported | Understanding existing code paths, discussing backend/API behaviour, debugging and refactoring approaches, planning unit/API/UI and end-to-end tests, interpreting model-evaluation evidence, and structuring technical documentation. |
| Example recorded activity | Assistance was used during frontend debugging and discussion of the presentation of similar-ticket results. A proposed formatting approach produced visible punctuation/bullet artefacts when checked in the UI, so it was not accepted as a verified fix. |
| How suggestions were handled | Suggestions were treated as proposals. They were checked against the existing code, data structures, API contracts, and user requirements. Changes that did not behave correctly were revised or rejected. |
| Validation | Source inspection, execution of relevant backend/API tests, review of API responses, and browser-based inspection of rendered UI behaviour. |
| Why it was useful | It reduced investigation and drafting time, helped organise unfamiliar implementation details, and provided a second perspective when planning tests or explaining technical decisions. |
| Could the work be completed without it? | Yes. The same work could be performed through source inspection, official documentation, manual debugging, and independently written tests. ChatGPT accelerated parts of the workflow but is not required for SupportIQ to run. |
| Main lesson | Plausible generated code can still fail with real data or UI edge cases. The developer must understand and verify every accepted change. |

**Responsible-use example:** The similar-ticket formatting attempt was not marked complete simply because a suggested implementation had been applied. Browser inspection exposed formatting defects, demonstrating the need to validate generated suggestions against actual application behaviour.

### 2.2 Other developer-facing assistants

The available project records do not establish that Claude, GitHub Copilot, Cursor, or the Gemini consumer chat interface were used to generate or modify SupportIQ source code. They are therefore not claimed as tools used in this report. If the developer used any additional assistant independently, its actual task, contribution, and validation should be added only after confirming that use.

## 3. AI/ML technologies integrated into SupportIQ

The following components are part of the application itself. Their model outputs are intermediate evidence for the application workflow; they do not all make final business decisions.

### 3.1 Google Gemini API — contextual language analysis and generation

| Item | Implementation |
|---|---|
| Service | Google Gemini API, called from the backend using the google-genai Python SDK. |
| Model selection | Read from the GEMINI_MODEL_NAME environment variable; the code default is gemini-3.5-flash-lite. The configured deployment value should be checked in the environment rather than assumed from the code default. |
| Runtime tasks | Multi-label ticket classification, extraction of ticket-impact signals, support-team recommendation, and ticket-summary generation. |
| Output format | Classification, priority-signal extraction, and team recommendation request JSON responses and validate the returned structure and allowed values. Summarization returns grounded text. |
| Why it was selected | These tasks require contextual interpretation of natural-language tickets, identification of multiple issues, and concise language generation. |
| Controls | Inputs are checked; structured responses are parsed and validated; category/team/signal values are constrained to configured or explicitly allowed values; failures are surfaced as unavailable/partial analysis rather than silently treated as valid decisions. |
| Limitations | Responses can be incomplete, unavailable, inconsistent, or incorrect. JSON validity does not guarantee factual correctness. The model may require retries or human review, and external API availability and credentials are operational dependencies. |

#### 3.1.1 Dynamic multi-label ticket classification

Gemini analyses the original ticket and can return:
- one primary category;
- zero or more secondary categories;
- identified issues and their categories;
- a status of classified, out_of_scope, or review; and
- a short reason.

The prompt is generated from the current category names and descriptions stored in the PostgreSQL classification_categories table. This means category configuration is data-driven: adding or changing a category in the database can update the allowed classification vocabulary without editing a hard-coded prompt list. The response is checked against the current configured categories, including primary/secondary consistency and identified-issue structure.

Gemini classification is compared with an independent BART zero-shot prediction. A match, disagreement, out-of-scope result, or unavailable model is represented explicitly. Human confirmation is available for classifications that require review; model agreement is not a substitute for ground-truth validation.

**Relevant implementation:** ai_engine/classification/gemini_classifier.py, ai_engine/classification/prompt_library.py, ai_engine/classification/category_store.py, and ai_engine/knowledge_base/pipeline.py.

#### 3.1.2 Priority-signal extraction (not final priority assignment)

Gemini extracts five evidence fields from the ticket:

- security;
- scope;
- severity;
- business impact; and
- workaround availability.

Each field is restricted to a defined set of values. The extractor rejects missing, unexpected, or invalid fields. The model does **not** return the authoritative ticket priority.

A separate deterministic Python rules engine evaluates the validated signals and category context to assign Critical, High, Medium, Low, or Review. Security concerns, business impact, service severity, scope, and evidence completeness are handled by explicit rules. Insufficient or conflicting evidence can result in Review. Sentiment is deliberately excluded from the priority decision, and workaround availability is contextual evidence rather than an automatic gate that suppresses a high priority.

This separation makes the operational priority decision more explainable and testable than accepting a free-form LLM priority label.

**Relevant implementation:** ai_engine/priority/gemini_extractor.py and ai_engine/priority/priority_engine.py.

#### 3.1.3 Support-team recommendation

Gemini recommends a primary support team and, when justified, additional teams from a fixed list of available teams and their responsibilities. The prompt asks the model to use evidence from the ticket, avoid unsupported root-cause assumptions, avoid duplicate teams, and return no recommendation when the information is insufficient.

The response is checked for the exact expected fields, allowed team names, role values, duplicate recommendations, and consistency between the primary team and the recommendation list. The recommendation is advisory routing information; it does not determine ticket priority or replace assignment and access-control rules.

**Relevant implementation:** ai_engine/team_recommendation/team_recommender.py and ai_engine/knowledge_base/pipeline.py.

#### 3.1.4 Ticket summarization

Gemini produces a concise two-to-three-sentence summary. The original ticket is the sole factual source. Category labels and identified issues are supplied only as auxiliary context and must not introduce facts absent from the original ticket.

The prompt explicitly prohibits inventing root causes, severity, urgency, business impact, affected users, attempted fixes, or recommendations. It requires uncertainty to be preserved and unsupported aspects to be omitted. Empty model output is treated as an error.

**Relevant implementation:** ai_engine/summarization/ticket_summarizer.py.

### 3.2 BART — facebook/bart-large-mnli

| Item | Implementation |
|---|---|
| Model | facebook/bart-large-mnli, loaded through the Hugging Face Transformers zero-shot-classification pipeline. |
| Runtime task | Independent ticket-scope assessment and zero-shot category prediction. |
| Category source | Candidate category descriptions are loaded from the current PostgreSQL classification_categories configuration. |
| Output | In-scope/out-of-scope result, predicted category, category score, and score details. |
| Why it was selected | It provides an independent pretrained natural-language classification approach that can be compared with Gemini rather than relying on one model alone. |
| Controls | The model first assesses whether a request is within the organisational support scope. Out-of-scope requests do not proceed to category prediction. Its result is compared with Gemini and can be sent for human review when the models disagree. |
| Limitations | Zero-shot results depend on label descriptions and ticket wording. A score is a model confidence-like output, not proof that a category is correct. |

BART and Gemini serve different but complementary roles: BART supplies an independent zero-shot prediction, while Gemini identifies primary and secondary categories and distinct issues. The comparison layer records match, disagreement, review, out-of-scope, and validation-unavailable states.

**Relevant implementation:** ai_engine/classification/category_classifier.py and ai_engine/knowledge_base/pipeline.py.

### 3.3 Horizon multilingual sentiment model — Horizon-Labs/multilingual-sentiment-small

| Item | Implementation |
|---|---|
| Model | Horizon-Labs/multilingual-sentiment-small, loaded through Transformers text-classification pipeline. |
| Runtime task | Predict positive, neutral, or negative sentiment from ticket text and extracted clauses. |
| Why it was selected | It provides pretrained multilingual sentiment inference without training a new sentiment model for the project. |
| Controls | The text is validated and truncated to the model's configured maximum input length. The overall ticket prediction is retained, and clause-level predictions are used to identify mixed sentiment. |
| Limitations | Sentiment is an estimate of language tone, not a measurement of operational urgency, customer impact, or priority. Model scores are not a substitute for labelled evaluation data. |

#### Clause-level sentiment handling

SupportIQ uses spaCy with the en_core_web_sm dependency parser to identify independent clauses. The Horizon sentiment model analyses the complete ticket and each extracted clause. If clause predictions contain more than one distinct sentiment label, the aggregated result is Mixed; if they agree, the shared label is used. The whole-ticket prediction is the fallback when no clauses are extracted.

This design helps avoid hiding contrasting statements in a single ticket—for example, a positive statement followed by a negative issue report. The overall model score is retained as the ticket-level score; it should not be interpreted as a calibrated confidence score for the Mixed aggregation label.

Sentiment is displayed as a separate analysis signal and is intentionally not used by the deterministic priority engine.

**Relevant implementation:** ai_engine/sentiment/models/horizon_sentiment.py, ai_engine/sentiment/clause_sentiment.py, and ai_engine/sentiment/sentiment_analyzer.py.

### 3.4 Sentence Transformers — sentence-transformers/all-MiniLM-L6-v2

| Item | Implementation |
|---|---|
| Model | sentence-transformers/all-MiniLM-L6-v2. |
| Runtime task | Convert knowledge-base query text and incoming ticket descriptions into semantic embedding vectors. |
| Vector size | 384 dimensions; embeddings are normalized before storage or similarity comparison. |
| Storage/search | PostgreSQL with pgvector; dense retrieval ranks records by vector similarity. |
| Why it was selected | Semantic embeddings can retrieve related support issues even when the wording differs from the incoming ticket. |
| Controls | Similarity is used for ranking, not as proof that a result is correct. The pipeline applies a Dense similarity threshold of 0.70 before displaying resolution guidance from eligible knowledge records. |
| Limitations | Semantically similar text may still refer to a different cause or context. Relevance depends on the knowledge-base content, embedding model, threshold, and evaluation examples. |

The model powers the dense component of the production hybrid retrieval pipeline. It is not itself a generative answer model and does not create a resolution.

**Relevant implementation:** ai_engine/knowledge_base/embedding_generator.py and ai_engine/knowledge_base/retriever.py.

### 3.5 BM25 lexical retrieval — rank-bm25

BM25 is a lexical information-retrieval algorithm, not a generative AI model. SupportIQ uses the rank-bm25 package to rank knowledge records based on overlapping terms after lowercase alphanumeric tokenization.

The BM25 retriever searches curated knowledge-base records and Supervisor-approved historical resolutions. It complements dense retrieval: lexical matching can preserve important product names, error terms, and technical phrases that may be diluted by semantic similarity.

The index is built from the current database records for a retrieval call. It does not modify source records or embeddings.

**Relevant implementation:** ai_engine/knowledge_base/bm25_retriever.py.

### 3.6 Reciprocal Rank Fusion (RRF)

RRF is a ranking-fusion algorithm, not a machine-learning model. SupportIQ combines the ranked outputs from dense MiniLM retrieval and BM25 retrieval. The default fusion constant is 60. Each source contributes a reciprocal-rank score, and the fused score determines the final hybrid ordering. Source ranks and retrieval-source metadata are retained for inspection.

The production hybrid retriever requests candidate pools from both retrieval methods and fuses them. This reduces dependence on either semantic similarity or exact lexical overlap alone.

**Relevant implementation:** ai_engine/knowledge_base/hybrid_retriever.py and ai_engine/knowledge_base/rrf_fusion.py.

### 3.7 Resolution recommendation: retrieval and human approval, not autonomous generation

SupportIQ's resolution guidance is retrieval-based. It does not use a separate generative model to invent a fix. The application retrieves candidate knowledge from:
- the curated knowledge_base corpus; and
- a separate corpus of Supervisor-approved historical ticket resolutions.

The hybrid retrieval pipeline combines dense and BM25 rankings using RRF. A Dense similarity score of at least 0.70 is required before an eligible candidate can expose resolution guidance. Verified historical resolutions must have verified status and valid source-ticket/resolution references. Curated Draft entries remain explicitly unverified even when they meet the threshold. Candidates that do not qualify for guidance can still be shown for discovery/manual review, without exposing their resolution steps.

The resolution workflow also records a Support Team member's attempted resolution and verification notes. A Supervisor separately approves or rejects the resulting knowledge candidate. Only approved, verified current resolutions enter the separate approved historical-resolution corpus. Client feedback can indicate whether a resolution worked, but this feedback is not itself Supervisor approval.

This is an important boundary: retrieval surfaces existing knowledge; SupportIQ does not claim that a generative model independently diagnosed the root cause or authored a verified solution.

**Relevant implementation:** ai_engine/knowledge_base/pipeline.py, ai_engine/knowledge_base/retriever.py, ai_engine/knowledge_base/bm25_retriever.py, backend/app/api/routes/resolutions.py, and the resolution-workflow database migrations.

## 4. Application workflow and separation of responsibilities

The main ticket-processing service coordinates the runtime analysis components. For an analysed ticket, the service attempts the following operations:

1. BART and Gemini classification comparison, plus hybrid knowledge retrieval and provisional team recommendation.
2. Gemini extraction of the five priority evidence signals, followed by deterministic priority assignment.
3. Horizon sentiment analysis with spaCy clause extraction and aggregation.
4. Gemini summary generation grounded in the original ticket.
5. Persistence of the ticket, model outputs, statuses, warnings, and recommendation data.

The analysis steps are isolated so that an unavailable AI component can produce a warning and a partial analysis state instead of automatically preventing every other analysis step from running. Ticket persistence is handled separately; a database insertion failure is reported as a ticket-save failure.

### Responsibility boundaries

| Component | What it does | What it does not do |
|---|---|---|
| Gemini classification | Identifies primary/secondary categories and issues from ticket context. | Does not make an unreviewable final classification decision when review is required. |
| BART | Supplies independent zero-shot scope/category predictions. | Does not establish ground truth. |
| Gemini priority extractor | Extracts five bounded impact signals. | Does not assign final priority. |
| Deterministic priority engine | Applies explicit rules to validated signals and category context. | Does not use sentiment as a priority input. |
| Horizon + spaCy | Analyses overall and clause-level sentiment. | Does not decide urgency or priority. |
| Gemini summarizer | Produces a concise summary of stated ticket facts. | Must not invent causes, impact, or fixes. |
| Gemini team recommender | Suggests teams from a bounded responsibility list. | Does not set priority or override authorisation. |
| MiniLM + BM25 + RRF | Retrieves and ranks similar knowledge records. | Does not generate or verify a resolution. |
| Support Team and Supervisor workflow | Records attempts, verification, approval/rejection, and knowledge promotion. | Does not treat an unapproved candidate as verified knowledge. |

## 5. Human oversight, security, and responsible operation

AI output and user authorisation are separate concerns. SupportIQ implements role-based access using backend authentication and authorisation checks. The application defines Client, Support Team, and Supervisor roles; backend route dependencies enforce permitted actions. Passwords are hashed, and authenticated sessions use signed bearer tokens with expiry. These security controls are conventional application logic, not AI features.

Human decision points include:
- confirming or correcting ticket classification when required;
- reviewing a priority result whose evidence is insufficient or conflicting;
- inspecting similar-ticket and resolution candidates before relying on them;
- recording resolution attempts and verification evidence; and
- Supervisor approval or rejection before a verified resolution is promoted into approved historical knowledge.

Model output must not bypass these controls. Team recommendations do not grant access or assign permissions. A model response cannot authorise a user, approve a resolution, or change a role.

Operational safeguards include environment-based API credentials, structured-output validation, bounded labels and values, error handling, retry handling for selected transient Gemini team-recommendation errors, and partial-analysis warnings. Secrets must not be committed to source control. Real customer information should not be sent to external AI services unless the applicable privacy, consent, and organisational requirements permit it.

## 6. Validation and evidence

The project uses different forms of evidence because software correctness, model quality, and human workflow correctness are different questions.

### 6.1 Source and contract validation

- Inspect model wrappers, prompts, allowed values, API schemas, and database persistence paths.
- Check that dynamic category and team values are validated against the authoritative configured lists.
- Check that retrieval metadata and verification status are retained when candidates are fused.
- Check that resolution guidance is withheld when the Dense relevance threshold or verification conditions are not satisfied.

### 6.2 Automated software testing

After the feature-branch integration was merged into main, the full backend automated test suite was run from the updated main branch:

| Evidence | Result |
|---|---:|
| Command | pytest tests -v |
| Passed | 289 |
| Failed | 0 |
| Skipped | 0 reported |
| Recorded execution time | 3.36 seconds |
| Result | PASS |

This is the recorded post-merge regression run. It verifies the automated test cases included in the repository at that checkpoint. It does not prove that every possible production scenario works, that every AI prediction is correct, or that every browser-based end-to-end workflow has been exercised.

### 6.3 Model and retrieval evaluation

Model-quality evidence is maintained separately in the Testing and Evaluation Report and evaluation artefacts. The project uses labelled synthetic examples for controlled checks, model comparisons, retrieval baselines, confusion matrices, and manual inspection where applicable.

The following distinctions must be preserved when reporting results:

- Accuracy on labelled examples is not the same as agreement between two models.
- Agreement on unlabelled real tickets is not proof of correctness.
- Retrieval rank or similarity is not the same as human-confirmed relevance.
- A valid JSON response is not proof that its contents are factually correct.
- Passing API or unit tests is not proof of model accuracy.
- A passing automated regression suite does not replace browser-based workflow validation.

### 6.4 Manual and failure-path review

Manual checks are used to inspect generated summaries, category disagreements, priority Review outcomes, sentiment clauses, team recommendations, retrieved candidates, and rendered UI output. Failure-path tests examine invalid inputs, missing configuration, unavailable model responses, malformed structured output, and database or retrieval errors where covered by the test suite.

The similar-ticket formatting example in Section 2.1 is retained as a practical reminder that UI output must be inspected with realistic data.

## 7. Why the selected tools are appropriate

| Need | Selected approach | Justification |
|---|---|---|
| Contextual, multi-issue category analysis | Gemini + dynamic database-backed category prompt | Handles natural-language context and secondary issues while respecting the configured category vocabulary. |
| Independent category comparison | BART zero-shot classification | Provides a second pretrained prediction path and exposes disagreement for review. |
| Evidence extraction for priority | Gemini structured extraction + deterministic Python rules | Uses contextual extraction while keeping the final operational decision explicit, bounded, and testable. |
| Customer tone analysis | Horizon multilingual sentiment model + spaCy clause parsing | Supports multilingual sentiment inference and preserves mixed sentiment across independent clauses. |
| Concise ticket summaries | Gemini with original-ticket-only grounding instructions | Produces readable summaries while explicitly limiting unsupported inference. |
| Support-team routing suggestions | Gemini with a fixed team/responsibility catalogue | Allows context-aware recommendations while constraining output to known teams and requiring evidence. |
| Similar knowledge discovery | MiniLM dense retrieval + BM25 + RRF | Combines semantic similarity with exact lexical relevance and a transparent rank-fusion method. |
| Reusable resolution guidance | Curated and Supervisor-approved knowledge retrieval | Uses reviewed existing knowledge instead of presenting unverified generative output as a confirmed fix. |

## 8. Limitations and lessons learned

- Generative models can hallucinate, omit details, return malformed output, or become temporarily unavailable.
- Model predictions depend on the wording and coverage of evaluation examples. Synthetic datasets do not fully represent production traffic.
- BART zero-shot performance depends on the category descriptions and the way a ticket is written.
- Dynamic categories require meaningful names and descriptions; database configurability does not guarantee good category design.
- Gemini priority signals can be wrong or incomplete. The deterministic rules engine can only make a sound decision when the extracted evidence is sound; otherwise it should return Review.
- Sentiment can be mixed or context-dependent. It must not be interpreted as urgency or business impact.
- Embedding similarity and BM25 scores have different meanings and scales. RRF combines ranks rather than pretending those raw scores are directly comparable.
- The 0.70 Dense threshold is an application relevance gate, not a universal guarantee of correctness.
- Draft curated knowledge is not verified knowledge. Supervisor approval is required before historical resolutions are promoted to the approved corpus.
- External model services introduce network, quota, credential, latency, and availability dependencies.
- Automated tests verify defined behaviours, not all possible inputs or all model outputs.

The main engineering lessons are to validate model output at system boundaries, separate extraction from deterministic decisions, retain uncertainty, preserve human approval for knowledge promotion, and report evaluation evidence without overstating what it proves.

## 9. Developer understanding and accountability

The developer should be able to explain and demonstrate:
- how FastAPI routes call the ticket-processing service;
- how BART and Gemini predictions are combined and how dynamic category definitions are loaded;
- how Gemini's five priority signals are validated and passed to deterministic priority rules;
- why sentiment is independent of priority;
- how spaCy extracts clauses and how mixed sentiment is aggregated;
- how Gemini summaries are constrained to facts in the original ticket;
- how team recommendations are restricted to the configured team catalogue;
- how MiniLM dense retrieval, BM25, and RRF work together;
- why a retrieval candidate is not automatically a verified resolution;
- how Support Team verification and Supervisor approval control knowledge promotion;
- how role checks protect API operations; and
- what the 289-test post-merge result does and does not demonstrate.

AI assistance does not replace the developer's responsibility to understand, explain, test, and maintain these components.

## 10. Scope and companion documentation

This report records the developer-facing ChatGPT assistance evidenced in the project history and the AI/ML and retrieval technologies present in the repository. It does not claim unverified use of other developer assistants.

For detailed system architecture, see the [Solution Architecture and Technical Design Document](SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md). For model metrics, datasets, retrieval comparisons, limitations, and broader test evidence, see the [Testing and Evaluation Report](TESTING_AND_EVALUATION_REPORT.md). For feature-level execution evidence, see the [End-to-End Testing Plan and Execution Checklist](END_TO_END_TESTING_PLAN_AND_EXECUTION_CHECKLIST.md).

---

**Accuracy note:** Model names, code defaults, validation behaviour, retrieval thresholds, and the post-merge automated test result in this report are based on the repository implementation and recorded test output at the documented main-branch checkpoint. Environment-specific values and future code changes must be rechecked before later submissions.
