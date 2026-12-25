# SupportIQ — Testing and Evaluation Report

**Project:** Support Ticket Intelligence (SupportIQ)  
**Evaluation date:** 19 December 2026  
**Scope:** AI/ML component testing and supporting backend/API verification

## 1. Purpose and scope

This report records the available test evidence for the seven AI/ML capabilities in SupportIQ:

1. Ticket category classification — BART and Gemini
2. Sentiment analysis
3. Priority signal extraction — Gemini
4. Priority assignment — deterministic rules engine
5. Ticket summarization — Gemini
6. Knowledge-base similarity and recommendations — Sentence Transformers and pgvector
7. Team recommendation — Gemini

The report distinguishes model-quality evaluation from software/API tests. A passing API test confirms expected application behavior for the tested case; it does not, by itself, establish model accuracy. Results on synthetic data and small manually judged samples are identified as such. No unmeasured quality scores are inferred.

## 2. Test environment and method

SupportIQ uses a FastAPI backend, Python AI modules, PostgreSQL with pgvector, Hugging Face Transformers, Sentence Transformers, and the Google Gen AI SDK. The frontend is React/Vite. UI/dashboard checks are outside the AI/ML evaluation scope of this report.

The evaluation evidence consists of:
- Saved synthetic ticket evaluation datasets and model prediction outputs.
- Model comparison and retrieval evaluation reports already present in the repository.
- Existing automated backend and API test results.
- Manual inspection of selected model outputs and known failure cases.

### 2.1 Automated software test results

| Test group | Result |
|---|---:|
| Backend unit tests | 70 passed |
| API tests | 74 passed |
| **Total** | **144 passed** |

These results verify the tested backend and API behavior. They should not be interpreted as 144 independent model-quality measurements.

### 2.2 Representative AI/ML test scenarios and outcomes

The following table summarizes representative scenario groups from the component evaluations. These are model-quality checks, not a substitute for the detailed per-component results below. The quality outcome is assessed against the stated checks: **Pass** means the stated check was met in the evaluated sample; **Partial** means execution completed but one or more quality limitations or errors remained; **Fail** means an explicit requirement in the scenario was not met. These are sample-specific outcomes, not production-readiness certifications.

| Scenario ID | Component | Test input / scenario | Expected behaviour | Observed result | Quality outcome |
|---|---|---|---|---|---|
| CLS-01 | Category classification | 120 synthetic tickets covering all eight supported categories (15 per category) | Predict the correct primary category; compare BART and Gemini against the expected label | BART: 86/120 correct (71.67%); Gemini: 113/120 (94.17%); Gemini macro F1 0.9404 | **PARTIAL** — both models produced results, but neither achieved error-free primary classification. Gemini performed better on this synthetic set. |
| SEN-01 | Sentiment analysis | 30 labelled synthetic examples across Positive, Neutral, and Negative | Predict the expected sentiment label | Horizon model: 29/30 (96.67%); CardiffNLP baseline: 24/30 (80.00%) | **PARTIAL** — Horizon missed one expected label; the sample is small and synthetic. |
| PRI-EXT-01 | Priority signal extraction | 120 synthetic tickets requiring five structured signals | Return valid values for security, scope, severity, business impact, and workaround | All 120 final records completed; exact five-field match 16/120 (13.33%); scope was weakest at 34.17% | **PARTIAL** — all records completed, but exact five-field agreement was low and scope extraction was weak. |
| PRI-ENG-01 | Priority assignment | 120 synthetic tickets with expected priority labels | Apply deterministic rules to validated signals and return the expected priority or Review | 56/120 correct (46.67%); no High-priority examples were present in the expected labels | **PARTIAL** — rule execution was evaluated, but agreement was limited and High-priority coverage could not be assessed. |
| SUM-01 | Ticket summarization | 13 synthetic ticket cases, including conflicting or underspecified context | Preserve key ticket facts, avoid unsupported claims, and follow the requested 2–3 sentence format | 13/13 reviewed outputs preserved the main facts with no observed unsupported additions; all were one sentence | **FAIL (format requirement)** — factual checks passed in this sample, but all 13 outputs failed the requested 2–3 sentence format. |
| KB-01 | Knowledge-base retrieval | Six synthetic issue queries compared with expected knowledge-base issues | Rank the expected issue highly and return a candidate match only when similarity meets the configured threshold | Expected issue appeared in top five for 4/6; ranked first for 3/6; only 1/6 crossed the 0.70 candidate-match threshold | **PARTIAL** — relevant issues appeared in several result sets, but ranking and threshold outcomes were limited in this small review. |
| TEAM-01 | Team recommendation | Nine synthetic tickets, including one vague/underspecified request | Recommend the correct primary team when evidence is sufficient and abstain when it is not | Primary team correct in 8/8 labelled cases; one appropriate abstention; one speculative additional-team suggestion observed | **PARTIAL** — primary-team checks and abstention succeeded in this sample, but one unsupported additional-team suggestion remained. |

**Interpretation of status:** The tables report observed performance rather than a universal pass/fail certification. A component can complete its test execution while still failing a quality expectation, as seen in priority extraction, priority assignment, and summarization format compliance. The detailed sections provide the metrics, error analysis, and limitations.



## 3. Ticket category classification — BART and Gemini

### 3.1 Test setup

Both classifiers were evaluated on the same 120-ticket synthetic dataset, with 15 examples for each of the eight supported categories:

- Technical Issue
- Payment / Billing
- Account / Authentication
- Application Performance
- Data / Reporting Issue
- General Inquiry
- Feature Request
- Other

BART uses `facebook/bart-large-mnli` for zero-shot classification. Gemini returns a structured classification response. Primary-category accuracy and macro F1 are reported separately from the relaxed category-identification check, which counts a category as identified when it appears as either primary or secondary.

### 3.2 Results

| Metric | BART | Gemini |
|---|---:|---:|
| Tickets evaluated | 120 | 120 |
| Correct primary categories | 86 | 113 |
| Primary accuracy | 71.67% | 94.17% |
| Macro F1 | 0.7093 | 0.9404 |
| Category identified as primary or secondary | 86/120 | 117/120 |
| Category-identification rate | 71.67% | 97.50% |
| Secondary-only correct identifications | 0 | 4 |
| Average inference latency | 5.2640 s | 1.3172 s |
| Out-of-scope outputs | 1 | 0 |
| Final unresolved errors | 0 | 0 |

Gemini's primary-category results by class:

| Category | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Technical Issue | 0.92 | 0.73 | 0.81 | 15 |
| Payment / Billing | 0.88 | 1.00 | 0.94 | 15 |
| Account / Authentication | 0.93 | 0.93 | 0.93 | 15 |
| Application Performance | 1.00 | 1.00 | 1.00 | 15 |
| Data / Reporting Issue | 1.00 | 1.00 | 1.00 | 15 |
| General Inquiry | 1.00 | 0.87 | 0.93 | 15 |
| Feature Request | 1.00 | 1.00 | 1.00 | 15 |
| Other | 0.83 | 1.00 | 0.91 | 15 |
| **Macro average** | **0.95** | **0.94** | **0.94** | **120** |

Gemini's average latency is the measured average model-call processing time and excludes the deliberate inter-request delay used during evaluation.

#### Gemini primary-category confusion matrix

Rows are expected categories and columns are predicted categories. The order is Technical Issue, Payment / Billing, Account / Authentication, Application Performance, Data / Reporting Issue, General Inquiry, Feature Request, Other.

```text
[[11  0  1  0  0  0  0  3]
 [ 0 15  0  0  0  0  0  0]
 [ 1  0 14  0  0  0  0  0]
 [ 0  0  0 15  0  0  0  0]
 [ 0  0  0  0 15  0  0  0]
 [ 0  2  0  0  0 13  0  0]
 [ 0  0  0  0  0  0 15  0]
 [ 0  0  0  0  0  0  0 15]]
```

#### Evaluation artifacts

The classification evaluation outputs are stored under `data/evaluation/classification_results/`:

- `bart_predictions.csv`
- `gemini_predictions.csv`
- `gemini_predictions_before_retry.csv` — original full-run snapshot before retry
- `model_comparison.csv`
- `classification_metrics.csv`

The evaluation and retry scripts are `ai_engine/classification/evaluation/evaluate_classification_metrics.py` and `ai_engine/classification/evaluation/retry_failed_gemini.py`, respectively. The final Gemini prediction file contains 120 completed records and zero unresolved errors. The original pre-retry snapshot is retained so the transient failures remain auditable.

### 3.3 Error analysis and handling

The Gemini confusion matrix showed the main primary-category errors:
- Three Technical Issue tickets were predicted as Other.
- One Technical Issue ticket was predicted as Account / Authentication.
- One Account / Authentication ticket was predicted as Technical Issue.
- Two General Inquiry tickets were predicted as Payment / Billing.

The final Gemini run had five transient HTTP 503 failures. The affected records were retried, and all 120 records completed successfully. The final evaluation therefore reports zero unresolved inference errors; the transient failures remain an operational reliability observation.

### 3.4 Interpretation

On this balanced synthetic dataset, Gemini outperformed BART on primary accuracy and macro F1, and its measured average latency was lower in this run. The results do not establish performance on a representative production distribution. Human review remains necessary for disagreements, uncertain outputs, and cases where the ticket description is ambiguous.

## 4. Sentiment analysis

### 4.1 Models and test data

The production model is `Horizon-Labs/multilingual-sentiment-small`. The baseline comparison model is `cardiffnlp/twitter-roberta-base-sentiment-latest`. Both produce Positive, Negative, or Neutral labels. Sentiment is evaluated independently and is not used as an input to the priority engine.

### 4.2 Synthetic evaluation

Both models were compared on the same 30 synthetic support-ticket samples.

| Metric | CardiffNLP baseline | Horizon Labs |
|---|---:|---:|
| Correct predictions | 24/30 | 29/30 |
| Agreement with expected labels | 80.00% | 96.67% |
| Neutral correctly classified | 4/10 | 9/10 |
| Negative correctly classified | 10/10 | 10/10 |
| Positive correctly classified | 10/10 | 10/10 |

One shared error was a factual laptop error-code report that both models classified as Negative instead of Neutral.

### 4.3 Real-ticket comparison and spot check

On 507 English support tickets without human-verified sentiment labels, model prediction distributions were:

| Prediction | CardiffNLP | Horizon Labs |
|---|---:|---:|
| Neutral | 404 | 473 |
| Negative | 103 | 33 |
| Positive | 0 | 1 |
| **Total** | **507** | **507** |

The models agreed on 432/507 tickets (85.21%) and disagreed on 75. This is agreement only; without verified labels it is not an accuracy score.

A separate manual spot check reviewed six real tickets provisionally expected to be Neutral. Horizon Labs matched all six provisional labels (6/6). This small sample is preliminary and not representative of all support tickets.

### 4.4 Interpretation and limitations

Horizon Labs was selected for production based on its higher result on the 30 synthetic examples, stronger Neutral identification in that sample, relevance of its model card to support-ticket text, and the small manual spot check. The synthetic set is small, the 507-ticket dataset has no human-verified labels, and the six-ticket spot check is too small to establish real-world accuracy. Representative human-labelled tickets are required for stronger validation.

## 5. Priority signal extraction — Gemini

### 5.1 Purpose and expected output

Gemini extracts five evidence-based signals from the ticket description:

| Signal | Allowed values |
|---|---|
| Security | Yes, Suspected, No, Unknown |
| Scope | Organization-wide, Multiple users, Individual, Unknown |
| Severity | Total outage, Degraded, Minor, Unknown |
| Business impact | Critical, Important, Non-critical, None, Unknown |
| Workaround | Available, Unavailable, Unknown |

The extractor is responsible for structured signal extraction, not final priority assignment. The prompt instructs it to use explicit evidence and avoid unsupported assumptions. Sentiment is not used.

### 5.2 Final evaluation results

The final saved prediction file contains 120 unique ticket records. Five transient API failures (SYN-044, SYN-049, SYN-093, SYN-096, and SYN-118) were retried successfully. All 120 records have a completed extraction status, with zero unresolved API errors. The following metrics were recalculated directly from the final saved predictions; no additional Gemini requests were made.

| Signal | Correct predictions | Accuracy |
|---|---:|---:|
| Security | 79/120 | 65.83% |
| Scope | 41/120 | 34.17% |
| Severity | 61/120 | 50.83% |
| Business impact | 106/120 | 88.33% |
| Workaround | 118/120 | 98.33% |
| **Exact match across all five signals** | **16/120** | **13.33%** |

The exact-match result counts a ticket as correct only when all five predicted signals match their corresponding expected labels. The mean recorded model-call latency across the 120 completed records was 1.2223 seconds.

### 5.3 Interpretation and limitations

Performance varies substantially by signal. Workaround extraction was strongest (98.33%), followed by business impact (88.33%). Security (65.83%) and severity (50.83%) were lower, while scope was the weakest signal (34.17%). Only 16 of 120 tickets (13.33%) matched all five expected signals simultaneously, showing that strong performance on individual fields does not imply reliable complete signal extraction.

These measurements are calculated against the evaluation dataset's expected labels. Ambiguous or contradictory expected labels can distort measured performance; for example, a ticket's narrative may describe impact across an office while its expected scope label says Individual. The results therefore reflect agreement with this synthetic evaluation set, not independently established production accuracy. Human review remains important when evidence is ambiguous or the extracted signals may affect priority assignment.

## 6. Priority assignment — deterministic rules engine

### 6.1 Method

The priority engine consumes the structured impact signals and applies deterministic rules to assign Low, Medium, High, Critical, or Review. It does not use sentiment. When evidence is insufficient or unknown, the engine can return Review rather than infer a priority.

### 6.2 Evaluation of the production rules engine

The production rules were evaluated end-to-end on 120 synthetic tickets.

| Metric | Result |
|---|---:|
| Correct predictions | 56/120 |
| Accuracy | 46.67% |
| Macro precision | 0.6123 |
| Macro recall | 0.6249 |
| Macro F1 | 0.4909 |

Per-priority results:

| Priority | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Low | 1.0000 | 0.4308 | 0.6022 | 65 |
| Medium | 0.5000 | 0.0690 | 0.1212 | 29 |
| High | 0.0000 | 0.0000 | 0.0000 | 0 |
| Critical | 0.6667 | 1.0000 | 0.8000 | 2 |
| Review | 0.2824 | 1.0000 | 0.4404 | 24 |

There were no ground-truth High examples, so High-priority performance cannot be assessed from this dataset. The engine correctly identified both Critical examples, but the support is only two. The macro-average precision, recall, and F1 scores are calculated across the four classes with ground-truth support (Low, Medium, Critical, and Review); the High class is excluded because its support is zero.

### 6.3 Error analysis

The engine frequently returned Review: 85 predictions were Review, of which 24 matched the expected label. The other 61 Review predictions corresponded to 35 expected Low tickets and 26 expected Medium tickets. This indicates that the current rules are conservative and often defer rather than make a more specific assignment.

Dataset-label ambiguity is another limitation. For example, SYN-014 describes employees across an office being unable to connect to Wi-Fi, while its expected scope label is Individual. Such mismatches make it difficult to distinguish a rule-engine error from a ground-truth labelling problem.

### 6.4 Experimental rule — not adopted

A separate offline experiment changed some Review outcomes to Medium for a narrowly defined combination of Unknown scope, Degraded severity, and limited business-impact values. It reported 53.33% accuracy on the same 120 records, but it also changed 45 predictions, corrected 15 previously incorrect predictions, and made seven previously correct predictions incorrect.

This experiment is not part of the production engine and is not adopted as the production result. The production baseline remains 46.67%. The experiment should not be treated as independent validation because it was tested on the same evaluation set.

### 6.5 Additional curated 25-scenario priority evaluation

This is a separate evaluation from the 120-ticket production-rules evaluation in Section 6.2. It uses 25 manually curated synthetic scenarios, with five expected examples for each final priority (Critical, High, Medium, Low, and Review). The dataset is `data/evaluation/priority_results/curated_priority_evaluation_final.csv`; the final Gemini signal predictions are in `data/evaluation/priority_results/final_gemini_signal_predictions.csv`. The final annotations include nine signal-label corrections made after checking that the evidence was explicit in each ticket description. No expected priority labels were changed. The labels were prepared with AI assistance and have not been independently validated by support-domain experts, so they are an evaluation reference set rather than independent ground truth.

#### Gemini signal extraction on the curated scenarios

The evaluation used the same production signal-extraction function as the application. All 25 model calls completed successfully in the final run.

| Signal | Correct fields | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---:|---:|---:|---:|---:|
| Security | 17/25 | 68.00% | 0.7500 | 0.6630 | 0.6974 |
| Scope | 24/25 | 96.00% | 0.9792 | 0.9643 | 0.9699 |
| Severity | 23/25 | 92.00% | 0.8750 | 0.9416 | 0.8855 |
| Business impact | 16/25 | 64.00% | 0.7463 | 0.6324 | 0.5956 |
| Workaround | 25/25 | 100.00% | 1.0000 | 1.0000 | 1.0000 |

Across the five signals, 105 of 125 fields matched the expected annotations (84.00%). All five signals matched exactly for 11 of 25 tickets (44.00%). Average extraction latency was 4.453 seconds per ticket. There were no failed or pending extractions in the final run. These are agreement measures against the curated AI-assisted annotations, not independently measured real-world accuracy.

The main disagreements involved Security (the model sometimes returned `No` where the expected label was `Unknown`) and Business impact (including `Critical` versus `Important`, and `Unknown` versus `Non-critical` or `None`). Two Severity records differed. Scope and Workaround had the strongest agreement in this sample.

#### Deterministic rule validation using expected signals

The separate validation script, `ai_engine/priority/evaluation/validate_curated_priority_dataset.py`, supplied the expected signal values to the deterministic priority engine. It produced 25 correct outcomes out of 25 (100.00%), with five examples in each priority class. This validates the rules for these curated signal combinations; it does not validate Gemini's ability to extract the signals or establish real-world priority accuracy.

#### End-to-end priority outcomes using Gemini-extracted signals

The predicted signal values from the final Gemini prediction file were passed through the current deterministic rules, using ticket category where required. The resulting priorities were compared with the expected labels.

| Expected priority | Correct outcomes | Agreement |
|---|---:|---:|
| Critical | 5/5 | 100.00% |
| High | 1/5 | 20.00% |
| Medium | 5/5 | 100.00% |
| Low | 5/5 | 100.00% |
| Review | 4/5 | 80.00% |
| **Overall** | **20/25** | **80.00%** |

The confusion matrix uses the class order Low, Medium, High, Critical, Review. Rows are expected outcomes and columns are outcomes produced using Gemini-extracted signals.

```text
             Predicted
Expected       Low  Medium  High  Critical  Review
Low              5       0     0         0       0
Medium           0       5     0         0       0
High             0       0     1         4       0
Critical         0       0     0         5       0
Review           0       1     0         0       4
```

Four High-priority scenarios were assigned Critical because Gemini extracted `Critical` business impact where the expected signal was `Important`. One Review scenario was assigned Medium because an unclear complaint was extracted as a `Degraded` functional failure. The deterministic engine applied its configured rules to the extracted values; these differences arose at the signal interpretation stage rather than from the rule-validation test.

The two priority evaluations answer different questions and must remain distinct: the 120-ticket evaluation in Section 6.2 measures the production rules on its 120-ticket dataset, while this 25-scenario evaluation separates rule behavior on expected signals from the end-to-end result using Gemini-extracted signals. Their scores must not be merged or compared as if they came from the same dataset.

#### Interpretation and limitations

The rule engine matched all 25 curated expected signal combinations, while the complete Gemini-signal-to-priority path matched 20 of 25 expected priority labels. Business-impact interpretation was the main observed source of disagreement in this sample. The 25 scenarios are small, synthetic, curated, and AI-assisted; they are useful for checking implementation behavior and identifying error patterns, but they are not statistically representative of live support traffic or independent expert-labelled ground truth. No prompt or priority-engine code change was made as a result of this evaluation.

Additional supporting output files are `data/evaluation/priority_results/final_priority_signal_metrics.csv`. Earlier source and audited annotation files were retained separately in the same evaluation-results area.

## 7. Ticket summarization — Gemini

### 7.1 Test setup

The summarization endpoint `POST /api/summarize-ticket` was tested against 13 manually reviewed synthetic ticket cases using the configured Gemini model, `gemini-3.5-flash-lite`. The cases covered common support categories, technical details, billing issues, feature requests, underspecified reports, and one conflicting-context case in which the supplied category/issue context did not match the original ticket description.

Each generated summary was compared with its source ticket for preservation of key facts, inclusion of important details, and unsupported additions. The test was a small manual content review, not a reference-summary benchmark or a statistically representative evaluation.

### 7.2 Results

| Evaluation check | Result |
|---|---:|
| Test cases submitted successfully | 13/13 |
| Summaries generated | 13/13 |
| Key ticket facts preserved in manual review | 13/13 |
| Unsupported facts observed | 0 |
| Important omissions observed | 0 |
| Conflicting-context case handled by prioritizing original ticket | 1/1 |
| Underspecified cases handled without inventing details | 4/4 |
| Requested 2–3 sentence format followed | 0/13 |

All 13 outputs were judged factually consistent with their input tickets in this sample. The conflicting-context case correctly prioritized the original ticket description rather than introducing the unrelated supplied category/issue context. In four underspecified cases, the summaries retained the stated uncertainty and did not invent missing details.

### 7.3 Observations and limitations

All 13 generated summaries consisted of one sentence, although the prompt requests a 2–3 sentence summary. This is a prompt-compliance limitation. The summaries were concise and readable, but the requested sentence-count constraint was not followed.

The first attempt at the additional edge cases produced HTTP 422 responses because the test script sent null values for optional list fields. The requests were corrected to send only the description, and the four cases then generated summaries successfully. These initial validation errors were test-request construction issues, not Gemini generation failures.

This evaluation is limited to 13 manually reviewed synthetic cases. It does not include human-written reference summaries, inter-reviewer agreement, ROUGE/BERTScore, a formal factual-consistency metric, production-distribution sampling, or latency analysis. The observed 13/13 result must not be interpreted as a general accuracy rate for real-world tickets. Future work should expand the dataset, use independent human reviewers and reference summaries, and adjust the prompt or output validation to enforce the requested 2–3 sentence format.

## 8. Knowledge-base similarity and recommendations

### 8.1 Current retrieval implementation

The production retriever uses `sentence-transformers/all-MiniLM-L6-v2` to generate normalized 384-dimensional embeddings and PostgreSQL/pgvector cosine-distance search. The knowledge base contains 864 rows. The configured similarity threshold is 0.70. The recommendation API defaults to top 5 results and accepts top_k values from 1 through 10.

### 8.2 Historical retrieval experiment

A repository evaluation compared the MiniLM embedding retriever with an experimental Cross-Encoder reranker using seven queries and 35 manually judged candidate pairs.

| Metric | Embedding retriever | Cross-Encoder reranker |
|---|---:|---:|
| Mean Precision@5 | 0.2857 | 0.2857 |
| Mean nDCG@5 | 0.7971 | 0.8359 |
| Top-1 relevant rate | 0.2857 | 0.4286 |

The reranker improved mean nDCG@5 and the top-1 relevant rate in this small experiment, but did not improve Precision@5. Relevance labels were assigned by manual inspection and are not independently verified ground truth. The Cross-Encoder is experimental and is not the current production retrieval component.

### 8.3 Current production retriever — six-query manual evaluation

The current production retrieval function was evaluated with six synthetic queries. For each query, the top-five results and similarity scores were inspected manually. The expected issue was considered retrieved when it appeared in the top five; this is a small case-based check, not a statistically representative benchmark.

| Test | Query topic | Expected issue | Expected issue rank | Top similarity | Pipeline status |
|---|---|---|---:|---:|---|
| KB-01 | Corporate Wi-Fi connection | NET007 — Network Outage Affecting Multiple Users | 1 | 0.7935 | candidate_match |
| KB-02 | Duplicate invoice charge/refund | PB001 — Duplicate payment charged | 3 | 0.6910 | manual_review |
| KB-03 | Login failure after password reset | AC002 — Password reset not working | 1 | 0.6868 | manual_review |
| KB-04 | Slow monthly sales report | AP012 — Slow report generation | 1 | 0.6931 | manual_review |
| KB-05 | Large CSV upload failure | No exact matching issue in inspected top five | — | 0.6627 | manual_review |
| KB-06 | Vague application failure | No unambiguous expected issue | — | 0.6493 | manual_review |

Summary of the manual review:

- The expected issue appeared in the top five for four of six queries (4/6). This count includes KB-02, where the correct duplicate-payment issue ranked third.
- The expected issue ranked first in three of six cases (KB-01, KB-03, and KB-04).
- Only KB-01 met the dense similarity threshold and the applicable source-eligibility requirements, producing `candidate_match`. The other five queries resulted in `manual_review`.
- KB-02 retrieved the correct duplicate-payment issue at rank three, but a less-specific additional-fees issue ranked first.
- KB-03 and KB-04 ranked the expected issue first but fell just below the threshold, so they were sent for manual review.
- KB-05 returned a related slow-upload issue, not an exact match for a large-file upload failure.
- KB-06 was deliberately vague; its loosely related results support retaining manual review rather than treating the top result as a confirmed match.

The six-query review suggests that the threshold can defer relevant first-ranked results when their scores are slightly below 0.70, while ranking can still place a relevant result below a less-specific result. Similarity scores are retrieval signals, not proof of semantic correctness.

The knowledge-base API test group separately recorded six passing software tests. Those tests verify the tested API behavior, not retrieval relevance. This six-query manual review is preliminary and must not be presented as a comprehensive benchmark. It does not establish production-wide accuracy or robust Precision@k, Recall@k, or MRR. Future evaluation should use a larger query set, independently reviewed relevance labels, and explicit retrieval metrics.

## 9. Team recommendation — Gemini

The team recommender uses Gemini (`gemini-3.5-flash-lite` by default) and the application's `TEAM_RESPONSIBILITIES` definitions. It returns a structured recommendation with a primary team, any additional teams, and supporting explanation/evidence. The response is validated against the allowed team names and structural requirements.

Nine synthetic cases (TEAM-01 to TEAM-09) were manually evaluated:

| Check | Result |
|---|---:|
| Structurally valid JSON responses | 9/9 |
| Correct primary team on cases with a designated expected team | 8/8 |
| Appropriate abstention for a vague ticket with no clear team | 1/1 |
| Final unresolved model/API failures | 0 |

For TEAM-09, the vague report “application is not working” produced no primary team and an empty recommendation list, which was the expected abstention. In TEAM-01, the primary team was correct, but an additional Database Team recommendation was speculative because the ticket did not provide evidence of a database problem. This is one observed unsupported additional recommendation in the sample.

TEAM-01 experienced a transient HTTP 503; retry succeeded. All nine cases ultimately completed. Explanations and cited evidence generally aligned with the ticket content in this sample.

This is a small synthetic manual evaluation, not a representative production benchmark. The 8/8 primary-team result applies only to the eight cases with designated expected teams; it must not be generalized as production accuracy. Future evaluation should use a larger human-labelled ticket-to-team dataset and measure top-1/top-k accuracy, unsupported additional recommendations, and reviewer acceptance.

## 10. Consolidated AI/ML evaluation status

| AI/ML component | Available evidence | Evaluation status |
|---|---|---|
| Category classification | 120-ticket BART/Gemini comparison, accuracy, macro F1, confusion analysis | Quantitatively evaluated on synthetic data |
| Sentiment analysis | 30-sample labelled comparison, 507-ticket unlabelled comparison, six-ticket manual spot check | Partially evaluated; real-world accuracy unverified |
| Priority signal extraction | 120 completed saved outputs; final per-signal metrics and exact-match rate recalculated from all 120 records | Quantitatively evaluated; low exact-match rate and weak scope extraction identified |
| Priority assignment | 120-ticket end-to-end production evaluation | Quantitatively evaluated; low accuracy and dataset limitations identified |
| Ticket summarization | 13 manually reviewed synthetic outputs; 13/13 factually consistent in this sample; one-sentence prompt-compliance issue | Small-sample manual content evaluation; generalization and formal benchmark metrics unavailable |
| KB similarity/recommendations | Six manually reviewed synthetic queries, six API tests, and historical seven-query experiment | Small-sample manual retrieval evaluation; production-wide quality unverified |
| Team recommendation | Nine manually reviewed synthetic cases; 8/8 primary-team assignments correct on labelled cases and one appropriate abstention | Small-sample manual evaluation; production-wide quality unverified |

## 11. Overall limitations and recommended improvements

1. **Synthetic evaluation data:** Classification and priority metrics are based on a limited synthetic dataset and may not represent production traffic.
2. **Ground-truth quality:** Some expected priority signal labels appear inconsistent with ticket descriptions. Review and correct labels before drawing strong conclusions.
3. **Priority performance:** The deterministic engine's 46.67% accuracy and frequent Review predictions show that its current rules need further evaluation and refinement. No change should be accepted solely because it improves results on the same test set.
4. **Resolution recommendation lifecycle:** The current interface supports accepting and saving a suggested resolution but does not provide an explicit reject action or persist rejection reasons. If the assignment requires both acceptance and rejection tracking, this remains an implementation gap; it must not be represented as completed in the documentation.
5. **Sentiment validation:** Obtain a representative human-labelled real-ticket dataset; model agreement is not a substitute for accuracy.
6. **Summarization quality:** A 13-case manual synthetic review found no factual errors or unsupported additions in the sampled outputs, but all outputs missed the prompt's requested 2–3 sentence format. Expand the evaluation with human reference summaries, independent reviewers, representative real tickets, and a prompt/output constraint check.
7. **Retrieval quality:** The six-query review found the expected issue in the top five for four cases and ranked it first in three. Expand the query set and independently judged relevance labels; report production-aligned Precision@k, Recall@k, and MRR.
8. **Team recommendation quality:** The nine-case review found correct primary teams in eight labelled cases, one appropriate abstention, and one speculative additional team. Collect a larger set of human-assigned teams and reviewer acceptance data to evaluate top-1/top-k accuracy and unsupported recommendations.
9. **External model availability:** Gemini requests can experience transient service errors. Retry behavior and graceful handling should remain covered by tests.
10. **Human oversight:** Model outputs are decision-support suggestions. Ambiguous classifications, low-confidence/unknown evidence, and recommendations should remain reviewable by a human.

## 12. Conclusion

SupportIQ's seven AI/ML capabilities have varying levels of evaluation evidence. Category classification has the strongest quantitative comparison in the available synthetic evaluation, with Gemini outperforming BART on the tested dataset. Sentiment selection is supported by a small labelled synthetic comparison and limited manual spot checking, but real-world accuracy remains unknown. Priority signal extraction completed all 120 saved records; final per-signal accuracy ranged from 34.17% to 98.33%, while exact five-signal agreement was 13.33%. The deterministic priority engine's measured accuracy is 46.67%, highlighting a clear area for improvement. Ticket summarization has now received a 13-case manual synthetic content review: all sampled outputs preserved the ticket facts without observed unsupported additions, but none followed the requested 2–3 sentence format. This small sample does not establish general performance. The current production knowledge-base retriever received a six-query manual evaluation: the expected issue appeared in the top five in four cases, but only one query met the dense similarity threshold and applicable source-eligibility requirements to produce a candidate match. Team recommendation received a nine-case synthetic review, with correct primary teams in eight labelled cases and one appropriate abstention; one speculative additional team was observed. Both evaluations remain small and do not establish production-wide quality.

The 144 passing backend and API tests provide supporting evidence that the tested software paths work. They do not replace model-quality evaluation. Further work should prioritize reliable human-labelled datasets, improvement of scope and severity extraction, and quality benchmarks for summarization, retrieval, and team recommendations.
