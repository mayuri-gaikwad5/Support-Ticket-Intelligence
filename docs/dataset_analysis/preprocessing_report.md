# Dataset Preprocessing Report

## 1. Objective

Prepare a clean, English-language historical IT support ticket corpus for the Similar Ticket Retrieval feature of the Support Ticket Intelligence system.

The original dataset contains ticket descriptions and category labels. The preprocessing workflow aims to retain meaningful English descriptions, consolidate repeated descriptions, and preserve historical ticket metadata.

## 2. Dataset Source

**Dataset:** Dataset 1  
**Raw directory:** `data/raw/dataset_1/`

| File | Records |
|---|---:|
| X_train.csv | 1,572 |
| y_train.csv | 1,572 |
| X_test.csv | 657 |
| y_test.csv | 657 |

The training and test files were inspected separately. The initial retrieval corpus was built from the training data only.

## 3. Preprocessing Workflow

### Step 1: Data Inspection

**Script:** `ai_engine/data/loader.py`

**Input:** Four original CSV files in `data/raw/dataset_1/`

The script loads the dataset and inspects:
- Number of rows and columns
- Column names and data types
- Missing values
- Sample records

**Result:** All four files loaded successfully. The training feature and label files contained 1,572 records each.

### Step 2: Data Validation and Duplicate Analysis

**Scripts:**
- `ai_engine/data/duplicate_analyzer.py`
- `ai_engine/data/duplicate_analysis_report.py`

The analysis checked:
- Duplicate ticket IDs
- Repeated ticket descriptions
- Category inconsistencies
- Exact description overlap between training and test data

**Findings:**
- No duplicate ticket IDs were found.
- Repeated descriptions were present.
- 33 unique descriptions overlapped between training and test data.
- One repeated description had conflicting category labels.

Detailed reports were saved under `data/interim/`.

Repeated descriptions were retained for analysis rather than deleted blindly.

### Step 3: Retrieval Corpus Creation

**Script:** `ai_engine/data/retrieval_corpus_builder.py`

**Input:** `X_train.csv` and `y_train.csv`

The feature and label files were joined using the ticket ID. Identical descriptions were grouped, while their ticket IDs, category labels, and ticket counts were preserved.

**Output:** `data/processed/retrieval_corpus.csv`

**Result:**
- Original training tickets: 1,572
- Unique descriptions: 962
- Repeated description groups: 53
- Conflicting category groups: 1

### Step 4: Text Quality Analysis

**Script:** `ai_engine/data/text_quality_analyzer.py`

The script examined:
- Description length
- Very short and very long descriptions
- Common anonymized placeholders
- Potentially weak or incomplete text

**Findings:**
- Descriptions varied considerably in length.
- Some records contained placeholders such as `[NAME]`, `[SERVER]`, and `[LOCATION]`.
- Some descriptions were short subject-like requests rather than detailed issue narratives.

This step was analytical and did not modify the corpus.

### Step 5: Text Cleaning

**Script:** `ai_engine/data/cleaner.py`

The cleaning process:
- Removed leading and trailing whitespace.
- Normalized repeated whitespace.
- Removed empty descriptions.

**Input:** `data/processed/retrieval_corpus.csv`  
**Output:** `data/processed/cleaned_retrieval_corpus.csv`

**Result:** 962 descriptions remained after cleaning.

### Step 6: Language Identification

**Script:** `ai_engine/data/language_filter.py`

The `langdetect` library was used to identify the likely language of each description.

Descriptions identified as English were retained for further review. Other languages and descriptions marked as unknown were not included in the English candidate corpus.

A minimum text-length check was used: descriptions shorter than 20 characters were marked as unknown because language detection on very short text can be unreliable.

**Input:** `data/processed/cleaned_retrieval_corpus.csv`

**Outputs:**
- `data/processed/english_retrieval_corpus.csv`
- `data/processed/unknown_language_tickets.csv`

**Result:**
- English-labelled descriptions: 724
- Other-language and unknown descriptions were separated for exclusion or further review.

Language detection was treated as an initial filter, not a perfect language classification method.

### Step 7: Content Quality Review

**Tool:** Claude-assisted review

The 724 English-labelled descriptions were reviewed for:
- Meaningful support-related content
- Mixed-language content
- Vague or insufficient descriptions
- Uncertain language identification

This review was AI-assisted and was not implemented as a Python preprocessing step.

**Input:** `data/processed/english_retrieval_corpus.csv`

**Outputs:**
- `data/processed/dataset_review_summary.csv`
- `data/processed/english_keep.csv`

**Review decisions:**

| Decision | Records |
|---|---:|
| KEEP | 514 |
| EXCLUDE_MIXED | 142 |
| EXCLUDE_VAGUE | 49 |
| MANUAL_REVIEW | 15 |
| EXCLUDE_NON_ENGLISH | 4 |
| **Total** | **724** |

Only records marked `KEEP` were passed to final corpus generation.

### Step 8: Final Duplicate Consolidation

**Script:** `ai_engine/data/finalize_retrieval_corpus.py`

**Input:** `data/processed/dataset_review_summary.csv`

The script:
1. Selects records with the `KEEP` status.
2. Groups identical descriptions.
3. Combines associated ticket IDs and category labels.
4. Preserves the total represented ticket count.
5. Stores ticket IDs and category labels as JSON arrays.
6. Validates the final output.

**Output:** `data/processed/english_keep_final.csv`

**Final validation results:**

| Metric | Result |
|---|---:|
| Reviewed records | 724 |
| Retained records before grouping | 514 |
| Unique descriptions | 507 |
| Represented historical tickets | 1,115 |
| Missing values | 0 |
| Empty descriptions | 0 |
| Duplicate descriptions | 0 |

The generated corpus was compared against the previously prepared final CSV. Both files had identical shapes and matching values across all five columns.

## 4. Final Corpus Structure

The final CSV contains:

| Column | Description |
|---|---|
| `text` | English support ticket description |
| `ticket_count` | Number of historical tickets represented by the description |
| `ticket_ids` | Associated historical ticket IDs |
| `category_labels` | Associated original category labels |
| `language` | Language label (`en`) |

## 5. Important Limitations

- Language detection may misclassify short or ambiguous descriptions.
- AI-assisted content review involves judgement and may not be perfectly accurate.
- Some retained descriptions are concise or subject-like rather than detailed narratives.
- Repeated descriptions may represent separate historical tickets.
- The original dataset does not provide verified sentiment, priority, team assignment, or resolution information.
- The original seven category labels do not directly match the eight categories specified in the project assignment.

## 6. Intended Use

The final corpus is the initial historical dataset for the Similar Ticket Retrieval feature.

It will be used to:
- Generate sentence embeddings for historical descriptions.
- Store embeddings and associated metadata.
- Retrieve the most similar historical tickets for a newly submitted ticket.
- Evaluate retrieval relevance using representative test queries.

Initial retrieval evaluations have been conducted. A historical experiment compared Sentence Transformer retrieval with experimental Cross-Encoder reranking using seven queries. A separate six-query manual evaluation examined the knowledge-base retrieval feature. Both evaluations provide preliminary evidence, but their small query sets do not establish performance across representative real-world support tickets. Further evaluation using a larger, representative, and consistently labelled query set is required.

## 7. Preprocessing Status

The preprocessing and final corpus generation steps described above have been executed and validated. The final corpus can be regenerated using `ai_engine/data/finalize_retrieval_corpus.py` from the review summary file.