# SupportIQ — AI Tools Utilization and Justification Report

**Project:** Support Ticket Intelligence & Resolution Recommendation System (SupportIQ)  
**Document purpose:** Explain how AI tools support development and how AI/ML technologies operate inside the application.  
**Repository baseline:** `main` after integration of dynamic classification, hybrid retrieval, and role-aware workflows.

---

## How to read this report

- This report follows the system in the order a reader is most likely to need it:

1. **Start with the distinction:** AI used to build the project versus AI used by the running application.
2. **Follow a ticket:** See how each model or algorithm contributes to ticket analysis.
3. **Understand the hand-offs:** Learn which component makes a prediction, which component makes a rule-based decision, and where a person must review or approve.
4. **Review the evidence:** See what has been tested and what the results do—and do not—prove.

- The central design principle is that **AI provides analysis and recommendations; application rules and authorised people retain control of operational decisions.**

## 1. Two different uses of AI

- SupportIQ uses AI in two separate contexts. Keeping them separate prevents confusion between a development assistant and a model that is actually part of the application.

| Context | What it means | Tools covered in this report |
|---|---|---|
| **Development assistance** | Tools used by the developer while understanding code, investigating issues, planning tests, interpreting results, and preparing documentation. | ChatGPT |
| **Runtime application intelligence** | Models and retrieval algorithms called by SupportIQ when it analyses tickets or searches support knowledge. | Gemini, BART, Horizon sentiment model, MiniLM embeddings, BM25, and Reciprocal Rank Fusion |

- A runtime model is an application dependency. Its presence in the source code does not mean that the developer used that provider's consumer chat product to write the code.

- AI-generated suggestions and model outputs are not treated as proof of correctness. The developer must verify implementation changes, and SupportIQ validates model responses and preserves human decision points where review or approval is required.

## 2. Development assistance

### 2.1 ChatGPT (OpenAI)

- ChatGPT was used as a development and engineering assistant. It is **not required by SupportIQ at runtime**.

| Area | How it supported development |
|---|---|
| Understanding the codebase | Discussing existing backend services, API behaviour, frontend flows, and relationships between modules. |
| Debugging and implementation planning | Exploring possible causes of defects and considering implementation approaches before changing code. |
| Testing | Organising unit, API, UI, and end-to-end test scenarios; interpreting test output and identifying unverified cases. |
| Evaluation | Helping interpret model-evaluation results and distinguish software test results from model-quality evidence. |
| Documentation | Structuring technical explanations and improving the clarity of project documentation. |

- **Example of verification:** During work on the presentation of similar-ticket results, a suggested formatting approach produced visible punctuation and bullet artefacts in the interface. The rendered result was inspected rather than assumed to be correct. This illustrates why AI-generated suggestions must be tested with actual application data and UI behaviour.

- **How suggestions were used:** Suggestions were treated as proposals, checked against the repository and project requirements, and revised or rejected when they did not work as intended. The same development tasks could be completed through source-code inspection, official documentation, manual debugging, and independently written tests; ChatGPT helped accelerate parts of that work but is not a project runtime dependency.

### 2.2 Other development assistants

- The available project records do not establish that Claude, GitHub Copilot, Cursor, or the Gemini consumer chat interface were used to generate or modify SupportIQ source code. They are therefore not listed as tools used. Additional tools should be added only if their actual use can be confirmed.

## 3. Runtime ticket-analysis flow

- This section explains what happens after a ticket is submitted and shows how the runtime components connect.

### 3.1 At a glance

- The ticket-processing service coordinates several analysis paths. They contribute different information to the ticket record; they do not all make the same decision.

```mermaid
flowchart TD
    A["Ticket submitted"] --> B["Ticket processing service"]
    B --> C["Classification: BART + Gemini"]
    B --> D["Priority evidence: Gemini"]
    B --> E["Sentiment: Horizon model + spaCy"]
    B --> F["Summary: Gemini"]
    B --> G["Knowledge retrieval: MiniLM + BM25 + RRF"]
    C --> H["Compare predictions and record review state"]
    D --> I["Validate five signals"]
    I --> J["Deterministic Python priority rules"]
    E --> K["Overall and clause-level sentiment"]
    F --> L["Grounded ticket summary"]
    G --> M["Rank similar knowledge records"]
    H --> N["Combine analysis results"]
    J --> N
    K --> N
    L --> N
    M --> N
    N --> O["Persist ticket and analysis results"]
    O --> P["Role-based workflow and human review"]
```

- The diagram is a conceptual view of the responsibilities and hand-offs. It does not imply that every external model call always succeeds. The service handles analysis failures as warnings or partial-analysis states where supported; persistence failures are handled separately.

### 3.2 Classification — Gemini and BART work as two prediction paths

- **What the feature needs:** Identify the support issue or issues in a ticket, determine whether the request is within support scope, and expose disagreement rather than hiding it.

- **Gemini's contribution:** Gemini performs contextual, multi-label classification. It can return a primary category, secondary categories, identified issues, a classification status (`classified`, `out_of_scope`, or `review`), and a reason.

- The prompt is built using the current category names and descriptions stored in the PostgreSQL `classification_categories` table. This makes the available category vocabulary configurable through data rather than requiring a fixed category list to be embedded in the prompt. The returned JSON is parsed and checked against the current configured categories. The implementation also checks the response structure and consistency between primary and secondary categories.

- **BART's contribution:** `facebook/bart-large-mnli` supplies an independent zero-shot scope/category prediction through the Hugging Face Transformers pipeline. Candidate category descriptions are obtained from the configured category set. The BART prediction is compared with Gemini's result.

- **How the results connect:** The comparison layer records whether the predictions match or disagree and whether the result needs review. Out-of-scope and unavailable/error states are also represented. A human can confirm or correct a classification when required. Agreement between two models is useful evidence, but it is not ground truth.

- **Why use both:** Gemini provides contextual multi-issue analysis, while BART provides a separate zero-shot prediction path. Their comparison makes disagreement visible instead of allowing one model's output to appear unquestionable.

- **Relevant implementation:** `ai_engine/classification/gemini_classifier.py`, `ai_engine/classification/prompt_library.py`, `ai_engine/classification/category_store.py`, `ai_engine/classification/category_classifier.py`, and `ai_engine/knowledge_base/pipeline.py`.

### 3.3 Priority — Gemini extracts evidence; Python decides priority

- **What the feature needs:** Determine operational priority using explicit ticket evidence, not simply the emotional tone of the customer's wording.

- Gemini extracts five bounded evidence signals:

1. Security
2. Scope
3. Severity
4. Business impact
5. Workaround availability

- The extractor validates the required fields and allowed values. Missing or malformed output must not be treated as valid evidence.

- The validated signals are passed to a **deterministic Python priority engine**. The rules engine combines the signals with category context to assign Critical, High, Medium, Low, or Review. Insufficient or conflicting evidence can lead to Review.

- This separation is important:

- Gemini interprets the ticket and extracts evidence.
- Python rules apply the defined priority policy.
- Sentiment is not an input to the priority decision.
- Workaround availability is contextual evidence; it must not automatically suppress a high-priority result.

- **Why use this approach:** Contextual language extraction benefits from an LLM, while the final priority policy remains explicit, repeatable, and testable in application code.

- **Relevant implementation:** `ai_engine/priority/gemini_extractor.py` and `ai_engine/priority/priority_engine.py`.

### 3.4 Sentiment — Horizon model and clause-level analysis

- **What the feature needs:** Identify the tone expressed in a ticket and avoid losing contrasting sentiment within a longer message.

- SupportIQ uses `Horizon-Labs/multilingual-sentiment-small` through the Transformers text-classification pipeline to predict positive, neutral, or negative sentiment.

- For clause-level analysis, spaCy's `en_core_web_sm` dependency parser identifies independent clauses. The sentiment model analyses the complete ticket and the extracted clauses:

- If the clauses express more than one sentiment label, the aggregate label is Mixed.
- If the extracted clauses agree, the shared label is used.
- If no clauses are extracted, the whole-ticket prediction is used as the fallback.

- This helps preserve contrast within a message—for example, when a customer says that a feature used to work well but is now failing. The overall model score is retained as the ticket-level score; it should not be interpreted as a calibrated confidence score for the Mixed aggregate label.

- **Important boundary:** Sentiment describes language tone. It does not establish urgency, business impact, or priority, and it is deliberately kept separate from the priority engine.

- **Why use this approach:** A multilingual pretrained model provides the sentiment predictions, while clause extraction helps identify mixed tone that a single whole-ticket label could obscure.

- **Relevant implementation:** `ai_engine/sentiment/sentiment_analyzer.py`, `ai_engine/sentiment/clause_sentiment.py`, and the Horizon model wrapper under `ai_engine/sentiment/models/`.

### 3.5 Ticket summary — Gemini with factual constraints

- **What the feature needs:** Give support staff a short, readable account of the reported issue without adding facts that the customer did not provide.

- Gemini generates a concise two-to-three-sentence summary. The original ticket is the factual source. Category labels and identified issues may provide context, but they must not introduce new facts.

- The prompt instructs the model not to invent root causes, severity, urgency, business impact, affected users, attempted fixes, or recommendations. It must preserve uncertainty and omit unsupported details. Empty model output is treated as an error.

- **Why use this approach:** A language model can make a long description easier to scan, while explicit grounding instructions and output checks reduce the risk of unsupported additions. The summary still requires sensible review; prompt instructions cannot guarantee factual accuracy.

- **Relevant implementation:** `ai_engine/summarization/ticket_summarizer.py`.

### 3.6 Support-team recommendation — Gemini suggests, application controls

- **What the feature needs:** Suggest the team whose documented responsibilities best match the ticket.

- Gemini receives ticket context and a bounded list of available teams and their responsibilities. It recommends a primary team and, when justified, additional teams. The prompt discourages unsupported root-cause assumptions and duplicate recommendations and allows no recommendation when evidence is insufficient.

- The response is checked for its expected structure, allowed team names and roles, duplicates, and consistency. The recommendation is advisory. It does not set ticket priority, grant access, change a user's role, or override backend authorisation.

- **Why use this approach:** The model can interpret the context of a ticket against team responsibilities, while a fixed catalogue and backend controls constrain what it can recommend.

- **Relevant implementation:** `ai_engine/team_recommendation/team_recommender.py` and `ai_engine/knowledge_base/pipeline.py`.

## 4. Similar-ticket and resolution knowledge flow

- Classification, priority, sentiment, summary, and team recommendation analyse the submitted ticket. Knowledge retrieval answers a different question:

- **Which existing support records are relevant to this ticket, and which of those records are eligible to provide resolution guidance?**

### 4.1 The two retrieval methods

- SupportIQ combines two complementary retrieval approaches.

| Retrieval component | What it contributes | Why it is useful |
|---|---|---|
| **Dense retrieval — MiniLM** | Converts ticket/query text and knowledge text into 384-dimensional embeddings using `sentence-transformers/all-MiniLM-L6-v2`. PostgreSQL with pgvector supports vector similarity search. | Finds conceptually related records even when they use different wording. |
| **Lexical retrieval — BM25** | Uses `rank-bm25` to rank records based on overlapping terms after tokenisation. | Preserves exact terms such as product names, error messages, and technical phrases. |

- Dense and lexical scores are not directly interchangeable. SupportIQ therefore combines their ranked lists using **Reciprocal Rank Fusion (RRF)** rather than treating the raw scores as if they shared one scale.

### 4.2 How hybrid retrieval connects the results

```mermaid
flowchart TD
    A["Ticket text / retrieval query"] --> B["Dense retrieval: MiniLM + pgvector"]
    A --> C["Lexical retrieval: BM25"]
    B --> D["Dense ranked candidates"]
    C --> E["Lexical ranked candidates"]
    D --> F["Reciprocal Rank Fusion"]
    E --> F
    F --> G["Hybrid ranked results"]
    G --> H["Eligibility and verification checks"]
    H --> I["Similar-ticket / knowledge results"]
    H --> J["Resolution guidance only when eligible"]
```

- RRF uses the rank positions from each retrieval method to calculate a fused ordering. The configured default fusion constant is 60. Source ranks and retrieval metadata help explain where a candidate came from.

- The Dense similarity threshold is 0.70 for the pipeline's resolution-guidance eligibility check. This threshold is an application rule, not a universal guarantee that a result is correct. A candidate may still be useful for discovery or manual inspection without being eligible to expose its resolution steps.

- **Relevant implementation:** `ai_engine/knowledge_base/embedding_generator.py`, `ai_engine/knowledge_base/retriever.py`, `ai_engine/knowledge_base/bm25_retriever.py`, `ai_engine/knowledge_base/hybrid_retriever.py`, and `ai_engine/knowledge_base/rrf_fusion.py`.

### 4.3 Retrieval is not the same as an approved resolution

- SupportIQ retrieves knowledge from two sources:

- curated records in the `knowledge_base` corpus; and
- a separate corpus of Supervisor-approved historical ticket resolutions.

- The application applies eligibility and verification checks before exposing resolution guidance. Curated Draft entries remain unverified even if they are relevant. Historical resolution guidance requires verified status and valid source-ticket/resolution references.

- The human workflow then controls knowledge promotion:

1. A Support Team member records a resolution attempt and verification notes.
2. The resulting candidate enters the Supervisor review process.
3. A Supervisor approves or rejects the candidate.
4. Only approved, verified current resolutions are promoted into the approved historical-resolution corpus.
5. Client feedback can indicate whether a resolution worked, but feedback alone is not Supervisor approval.

- **Why this matters:** Retrieval finds potentially useful existing knowledge. It does not independently diagnose a root cause, generate a verified fix, or approve its own recommendation.

- **Relevant implementation:** `backend/app/api/routes/resolutions.py`, the knowledge-base retrieval modules above, and the resolution-workflow database migrations.

## 5. Human oversight and role-based control

- AI analysis and user authorisation are separate responsibilities.

- SupportIQ implements Client, Support Team, and Supervisor roles. Backend authentication and route-level authorisation checks control which actions each role may perform. Password hashing and signed, expiring bearer tokens are security mechanisms in the application; they are not AI features.

- Human decision points include:

- confirming or correcting a classification when review is required;
- examining a priority result marked Review;
- assessing whether a retrieved similar ticket is genuinely relevant;
- recording resolution attempts and verification evidence; and
- approving or rejecting a resolution candidate before it becomes approved historical knowledge.

- A model response cannot authorise a user, change a role, grant access, approve a resolution, or bypass a backend permission check. A team recommendation is not an access-control decision.

- Operational safeguards include environment-based API credentials, structured-response validation, bounded category/team/signal values, error handling, and partial-analysis warnings where supported. Secrets must not be committed to source control. Customer information should be sent to external AI services only when applicable privacy, consent, and organisational requirements permit it.

## 6. Why these tools were selected

- The selection is based on the task each component performs—not on treating every component as an interchangeable AI model.

| Application need | Selected component(s) | Reason for selection |
|---|---|---|
| Contextual, multi-issue classification | Gemini | Interprets natural-language context and identifies primary and secondary issues. |
| Independent classification comparison | BART zero-shot classification | Provides a separate pretrained prediction path and makes disagreement visible. |
| Priority evidence extraction | Gemini | Extracts contextual evidence into bounded fields. |
| Final priority assignment | Deterministic Python rules | Keeps the operational priority policy explicit, repeatable, and testable. |
| Sentiment analysis | Horizon multilingual model + spaCy | Provides sentiment predictions and clause-level handling of mixed tone. |
| Ticket summarisation | Gemini | Produces concise text from the original ticket under factual constraints. |
| Team recommendation | Gemini + fixed team catalogue | Matches ticket context to known team responsibilities while constraining outputs. |
| Similar knowledge discovery | MiniLM + pgvector, BM25, and RRF | Combines semantic similarity and exact lexical matching into one ranked result list. |
| Verified resolution guidance | Retrieval + Support Team verification + Supervisor approval | Reuses reviewed knowledge without treating an unverified candidate as an approved fix. |

## 7. Validation and project evidence

- Software tests, model evaluation, retrieval evaluation, and human workflow checks answer different questions. They must be reported separately.

### 7.1 Post-merge automated regression

- After the feature-branch integration was merged into `main`, the backend automated test suite was run from the updated branch.

| Evidence | Recorded result |
|---|---:|
| Command | `pytest tests -v` |
| Passed | **289** |
| Failed | **0** |
| Skipped | **0 reported** |
| Execution time | **3.36 seconds** |
| Outcome | **PASS** |

- This result confirms that the 289 automated tests in the executed suite passed at that checkpoint. It does not prove that every possible production scenario works, that all AI predictions are correct, or that every browser-based end-to-end workflow has been completed.

### 7.2 Model and retrieval evaluation

- Model-quality evidence is maintained in the Testing and Evaluation Report and the repository's evaluation artefacts. The project uses labelled examples, model comparisons, retrieval baselines, confusion matrices, and manual inspection where applicable.

- Interpret the evidence carefully:

- Accuracy on labelled examples is different from agreement between two models.
- Agreement on unlabelled real tickets is not proof of correctness.
- A retrieval score or rank is not the same as human-confirmed relevance.
- Valid JSON is not proof that the returned information is factually correct.
- Passing unit or API tests is not proof of model accuracy.
- A passing backend regression suite does not replace browser-based workflow validation.

### 7.3 Manual and failure-path review

- Manual review is used to inspect summaries, classification disagreements, priority Review outcomes, clause-level sentiment, team recommendations, retrieved candidates, and rendered UI output. Failure-path tests cover areas such as invalid input, missing configuration, unavailable model responses, malformed structured output, and database or retrieval errors where those scenarios are included in the test suite.

- The similar-ticket formatting example in Section 2.1 demonstrates why rendered output must be checked with realistic data rather than accepted from a code suggestion alone.

## 8. Limitations and lessons learned

- Generative models can hallucinate, omit information, return malformed output, or become temporarily unavailable.
- Model predictions depend on ticket wording and evaluation-set coverage. Synthetic examples do not fully represent production traffic.
- BART zero-shot results depend on the quality of category descriptions and the wording of the ticket.
- Dynamic category configuration makes the vocabulary editable; it does not guarantee that category definitions are well designed.
- Gemini may extract incorrect or incomplete priority signals. The rules engine depends on the quality of the evidence it receives and should return Review when evidence is insufficient or conflicting.
- Sentiment is context-dependent and can be mixed. It must not be interpreted as operational urgency or business impact.
- Dense similarity and BM25 scores have different meanings and scales. RRF combines ranks instead of assuming those raw scores are directly comparable.
- The 0.70 Dense threshold is a configured relevance gate, not a guarantee of correctness.
- Draft curated knowledge is not verified knowledge. Supervisor approval is required before historical resolutions are promoted to the approved corpus.
- External model services introduce network, quota, credential, latency, and availability dependencies.
- Automated tests verify defined behaviours, not every possible input or model output.

- The main engineering lessons are to validate model output at system boundaries, separate evidence extraction from deterministic decisions, preserve uncertainty, require human approval for knowledge promotion, and report evaluation evidence without overstating what it proves.

## 9. Developer understanding and accountability

- The developer should be able to explain the complete chain, not just name the tools:

1. How a FastAPI route passes a ticket to the ticket-processing service.
2. How dynamic category definitions are loaded and used by Gemini and BART.
3. How classification predictions are compared and when human confirmation is needed.
4. How Gemini's five priority signals are validated and passed to deterministic Python rules.
5. Why sentiment is analysed separately and does not determine priority.
6. How spaCy extracts clauses and how mixed sentiment is aggregated.
7. How Gemini's summary is constrained to facts in the original ticket.
8. How team recommendations are restricted to the configured team catalogue.
9. How MiniLM dense retrieval and BM25 produce ranked candidates and how RRF fuses them.
10. Why a retrieved candidate is not automatically a verified resolution.
11. How Support Team verification and Supervisor approval control knowledge promotion.
12. How backend role checks protect actions independently of AI recommendations.
13. What the 289-test post-merge result demonstrates—and what it does not.

- AI assistance does not replace the developer's responsibility to understand, explain, test, and maintain the system.

## 10. Related project documentation

- Use the companion documents for deeper detail rather than repeating every implementation and test record here:

- [Solution Architecture and Technical Design](SOLUTION_ARCHITECTURE_AND_TECHNICAL_DESIGN.md) — system components, architecture, and technical design.
- [Testing and Evaluation Report](TESTING_AND_EVALUATION_REPORT.md) — model metrics, datasets, retrieval comparisons, and evaluation limitations.
- [End-to-End Testing Plan and Execution Checklist](END_TO_END_TESTING_PLAN_AND_EXECUTION_CHECKLIST.md) — feature-level test scenarios and execution evidence.
- [Implementation History and Verification Record](IMPLEMENTATION_HISTORY_AND_VERIFICATION_RECORD.md) — historical implementation and verification evidence.

---

- **Accuracy note:** This report describes the implementation and recorded test evidence at the documented `main`-branch checkpoint. The Gemini model default is read from `GEMINI_MODEL_NAME` and may be overridden by the runtime environment. Environment-specific settings and future code changes must be rechecked before later submissions.
