# SupportIQ — AI Tools Utilization and Justification Report

**Project:** Support Ticket Intelligence & Resolution Recommendation System (SupportIQ)  
**Document:** AI Tools Utilization and Justification Report  
**Purpose:** Record how AI tools contributed to development, how their outputs were reviewed, and what was learned.

---

## 1. Purpose and responsible-use statement

AI tools can accelerate software development, debugging, documentation, and analysis. Their outputs are suggestions, not proof of correctness. The developer remains responsible for understanding the implementation, checking generated content against the repository, testing behaviour, and correcting or rejecting inaccurate output.

This report distinguishes two different uses of AI in SupportIQ:

1. **AI tools used by the developer during software development**, such as ChatGPT.
2. **AI/ML models integrated into SupportIQ as application functionality**, such as Gemini, BART, the sentiment model, and Sentence Transformers.

An AI model integrated into the product is not automatically evidence that the developer used that product as a coding assistant. These categories are documented separately to avoid overstating tool usage.

## 2. Developer-facing AI tools

### 2.1 ChatGPT

| Required item | Recorded usage |
|---|---|
| Tool name | ChatGPT (OpenAI) |
| Purpose | Development assistance, debugging support, code review/refactoring discussion, test planning, evaluation interpretation, and technical documentation support. |
| Specific development activity | Used during SupportIQ frontend debugging and refactoring, including work on the presentation/formatting of similar-ticket results. Also used to reason through backend/API behaviour, AI/ML evaluation evidence, and project documentation structure. |
| Why it was needed | To accelerate investigation of unfamiliar code paths, explore implementation approaches, identify potential defects, structure test cases, and explain technical concepts during development. |
| Was output used directly or modified? | Suggestions were treated as drafts rather than authoritative changes. In a frontend formatting task, an assistant-proposed formatting function was applied for testing, but the output still produced visible formatting artefacts (including repeated punctuation/bullet-like fragments). It was therefore not accepted as a verified fix. Other code and documentation suggestions were reviewed against the project context before use. |
| How was it validated? | By inspecting the affected frontend behaviour, testing the returned similar-ticket display, checking API responses and source code, and using the project's automated backend/API tests where relevant. The formatting issue demonstrates why visual/manual validation is necessary in addition to accepting generated code. |
| Could the task have been done without the tool? | Yes. The developer could inspect the code, consult official documentation, debug manually, write tests, and prepare the report independently. ChatGPT reduced investigation and drafting time; it was not a required runtime dependency of SupportIQ. |
| What was learned? | Generated code can be syntactically plausible but fail on real data or edge cases. A developer must trace inputs and outputs, understand the function being changed, test representative examples, inspect the UI, and reject or revise output that does not meet requirements. AI assistance does not transfer implementation responsibility away from the developer. |

**Responsible-use example:** The similar-ticket formatting attempt was not treated as complete merely because generated code had been applied. Manual testing exposed formatting artefacts, so the result was not accepted as a validated solution. This is an example of evaluating generated output rather than blindly copying it.

### 2.2 Other developer-facing AI assistants

The available project conversation evidence does not establish that Claude, GitHub Copilot, or Cursor were used to generate or modify SupportIQ source code. They are therefore not listed as tools used in this project.

If any of these tools were used independently outside the recorded development sessions, add a separate entry describing the actual task, output, changes, validation, and learning. Do not claim usage simply because a tool was available.

## 3. AI/ML services and models integrated into SupportIQ

The following technologies are application dependencies, not automatically developer-facing coding assistants. They are documented here because they are important AI components of the solution.

### 3.1 Google Gemini

| Required item | Recorded usage |
|---|---|
| Tool/model | Google Gemini API, accessed by the backend through the `google-genai` SDK. The configured default model is `gemini-3.5-flash-lite`. |
| Purpose in SupportIQ | Contextual ticket-category analysis, extraction of priority signals, ticket summarization, and support-team recommendation. |
| Specific development activity | Integrated as an external inference service called by backend AI-engine modules. Outputs are consumed by the ticket-processing workflow and validated where structured output is required. |
| Why it was needed | These tasks require contextual interpretation and natural-language generation beyond simple fixed keyword matching. |
| Was output used directly or modified? | Model responses are not treated as trusted instructions or automatically correct decisions. Structured outputs are parsed/validated and used as inputs to application logic. Priority assignment is performed separately by deterministic rules rather than accepting a Gemini-generated priority as the final decision. |
| How was it validated? | Through component-specific synthetic evaluation sets, API tests, output-structure checks, retry/error testing, and manual review. The Testing and Evaluation Report records the measured results and limitations. |
| Could the task have been done without the tool? | Some tasks could be implemented using rules or other locally hosted models, but contextual language analysis and generation would require a different model or substantial additional engineering. Gemini is an external dependency, not the only theoretically possible implementation. |
| What was learned? | External LLMs can return useful contextual results but can also be unavailable, inconsistent, or overconfident. Structured validation, bounded allowed values, retries, human confirmation, and a deterministic fallback/decision layer are important. |

**Important distinction:** Gemini is used by SupportIQ at runtime as an AI service. This report does not claim that the developer used the Gemini web application as a coding assistant unless separately confirmed.

### 3.2 BART — `facebook/bart-large-mnli`

| Required item | Recorded usage |
|---|---|
| Tool/model | Hugging Face Transformers model `facebook/bart-large-mnli`. |
| Purpose in SupportIQ | Zero-shot ticket-category prediction and comparison with Gemini category analysis. |
| Specific development activity | Integrated into the classification pipeline and evaluated against expected category labels. |
| Why it was needed | It provides an independent pretrained classification approach for category prediction and model comparison. |
| Was output used directly or modified? | The predicted category and score are inference outputs. They are retained as model results and used according to the application's category-processing logic; human confirmation remains available. |
| How was it validated? | Evaluated on 120 synthetic tickets across eight categories; results are documented in the Testing and Evaluation Report. |
| Could the task have been done without the tool? | Yes, with another classifier, a fine-tuned model, or a rule-based baseline, but the project would lose this independent pretrained-model comparison. |
| What was learned? | Zero-shot classification performance depends on label definitions and input wording. A model prediction should be evaluated per category and compared with labelled examples rather than assumed correct. |

### 3.3 Sentiment model — `Horizon-Labs/multilingual-sentiment-small`

| Required item | Recorded usage |
|---|---|
| Tool/model | Pretrained sentiment model `Horizon-Labs/multilingual-sentiment-small`. |
| Purpose in SupportIQ | Predict positive, neutral, or negative sentiment from ticket text. |
| Specific development activity | Integrated into the sentiment inference module and compared with a CardiffNLP baseline during evaluation. |
| Why it was needed | Sentiment provides an additional signal about the tone of a customer message. |
| Was output used directly or modified? | The model label and score are returned as sentiment-analysis output. Sentiment is intentionally not used by the deterministic priority engine. |
| How was it validated? | Evaluated on 30 labelled synthetic examples and compared on a set of 507 real tickets without human labels; a six-ticket manual spot check was also recorded. The report distinguishes accuracy on labelled examples from agreement on unlabelled real tickets. |
| Could the task have been done without the tool? | Yes, using another pretrained model or a rule-based sentiment approach, but model-based multilingual inference would need an alternative implementation. |
| What was learned? | Agreement between models on unlabelled data is not the same as accuracy. Reliable quality claims require human-labelled ground truth, and sentiment should not be treated as a proxy for operational urgency. |

### 3.4 Sentence Transformers — `sentence-transformers/all-MiniLM-L6-v2`

| Required item | Recorded usage |
|---|---|
| Tool/model | Sentence Transformers pretrained embedding model `sentence-transformers/all-MiniLM-L6-v2`. |
| Purpose in SupportIQ | Generate normalized 384-dimensional embeddings for semantic knowledge-base retrieval. |
| Specific development activity | Integrated into embedding generation and retrieval, with vectors stored and queried through PostgreSQL/pgvector. |
| Why it was needed | Keyword matching alone can miss semantically related tickets expressed with different wording. |
| Was output used directly or modified? | The embedding vectors are used as retrieval representations. Similarity scores are ranked and passed through the application's threshold and manual-review logic; a high score is not treated as proof of relevance. |
| How was it validated? | Tested using six synthetic knowledge-base queries and a separate historical retrieval experiment. Retrieval ranking and threshold behaviour are described in the Testing and Evaluation Report. |
| Could the task have been done without the tool? | Yes, using keyword/full-text search or another embedding model, but semantic vector retrieval would require an alternative representation and index. |
| What was learned? | Embedding similarity is useful for ranking but does not guarantee that the top result is the exact answer. Thresholds and ranking need evaluation against human relevance judgements. |

## 4. Validation practices used in the project

Generated code, model outputs, and documentation were reviewed using multiple forms of validation:

1. **Source inspection:** Check that a proposed change fits the existing module boundaries, schemas, database fields, and API contracts.
2. **Automated tests:** Run backend and API test suites. The recorded project test status is 70 backend tests and 74 API tests passing (144 total) at the documented checkpoint.
3. **Component evaluation:** Compare model predictions with prepared expected labels and calculate relevant metrics rather than relying on a few successful examples.
4. **Manual review:** Inspect summaries, team recommendations, retrieval results, UI rendering, and human-confirmation workflows for unsupported or confusing outputs.
5. **Failure testing:** Check invalid requests, missing/ambiguous inputs, and transient external model errors.
6. **Evidence-based reporting:** Keep synthetic accuracy, real unlabelled model agreement, API test results, and manual observations distinct.

Passing software tests demonstrates that the tested software behaviour worked for those test cases. It does not prove that every AI prediction is correct or that the application is production-ready.

## 5. What the developer learned

The use of AI tools and AI/ML services reinforced the following engineering practices:

- Treat generated code as a proposal that must be understood, reviewed, and tested.
- Do not paste code into a project without understanding its inputs, outputs, side effects, and dependencies.
- Validate UI changes in the browser using realistic data; unit tests alone may not reveal display defects.
- Validate LLM output formats and allowed values before using the results in business logic.
- Keep deterministic business decisions separate from generative model output when auditability is important.
- Preserve human review for uncertain categories, priorities, and recommendations.
- Distinguish model accuracy from model agreement and distinguish both from API/software test pass rates.
- Record model limitations and failed cases rather than reporting only successful examples.
- Keep API credentials and customer data out of prompts, source control, and public documentation unless their use is explicitly approved and protected.

## 6. Developer understanding and accountability

The developer is responsible for explaining the significant implementation decisions in SupportIQ, including:
- why the frontend communicates with FastAPI rather than directly with the database;
- how the ticket service coordinates the analysis pipeline;
- what each model contributes and what it does not decide;
- how Gemini priority signals are validated and passed to the deterministic priority engine;
- how embeddings and pgvector retrieve similar knowledge-base issues;
- how partial AI failures differ from database persistence failures;
- how human confirmation is stored; and
- how the evaluation evidence supports, or limits, each quality claim.

AI assistance does not replace the need to understand these components. Before submitting or presenting this report, the developer should be able to explain each listed workflow, identify the corresponding source modules, and demonstrate the relevant test or UI behaviour.

## 7. Scope and accuracy note

This report records developer-facing ChatGPT assistance and the AI/ML models known to be integrated into SupportIQ based on available project evidence. It does not assert use of Claude, GitHub Copilot, Cursor, or the Gemini consumer chat interface as coding assistants. If additional tools were used outside the recorded project sessions, their actual use should be added by the developer before final submission.

The companion [Solution Architecture and Technical Design Document](SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md) describes the system design. The [Testing and Evaluation Report](TESTING_AND_EVALUATION_REPORT.md) contains the detailed model metrics and test evidence.
