# Sentiment Analysis – Model Evaluation

## 1. Objective

The sentiment analysis module classifies support ticket descriptions into three categories:

- **Positive**
- **Negative**
- **Neutral**

Sentiment is analyzed independently of ticket priority. Urgency, technical problems, or negative-sounding technical terminology alone should not result in a Negative classification.

## 2. Models Evaluated

### Baseline: CardiffNLP

- Model: `cardiffnlp/twitter-roberta-base-sentiment-latest`
- Originally trained for social media sentiment analysis.
- Used as the baseline for comparison.

### Selected Model: Horizon Labs

- Model: `Horizon-Labs/multilingual-sentiment-small`
- Supports 41 languages.
- Model card explicitly mentions support tickets and factual requests.
- Used as the production sentiment model.

The selection is based on the evaluation performed for this project. It does not establish general superiority across all datasets.

## 3. Synthetic Dataset Evaluation

Both models were evaluated using the same 30 synthetic support ticket samples.

| Metric | CardiffNLP | Horizon Labs |
|---|---:|---:|
| Correct predictions | 24/30 | 29/30 |
| Overall agreement with expected labels | 80.00% | 96.67% |
| Neutral | 4/10 | 9/10 |
| Negative | 10/10 | 10/10 |
| Positive | 10/10 | 10/10 |

Horizon Labs performed better on this synthetic test set, particularly in identifying Neutral tickets.

One shared error involved a factual laptop error-code report that both models classified as Negative instead of Neutral.

**Important:** These results represent performance on a small synthetic dataset, not real-world accuracy.

## 4. Real Dataset Model Comparison

The models were also executed on the 507-ticket English dataset:

`data/processed/english_keep_final.csv`

### Prediction Distribution

| Prediction | CardiffNLP | Horizon Labs |
|---|---:|---:|
| Neutral | 404 | 473 |
| Negative | 103 | 33 |
| Positive | 0 | 1 |
| Total | 507 | 507 |

- Model agreement: 432/507 (85.21%)
- Disagreements: 75 tickets

CardiffNLP classified more technical support requests as Negative, while Horizon Labs classified more tickets as Neutral.

This suggests Horizon Labs may be more suitable for the factual nature of the support-ticket dataset. However, these prediction distributions and agreement figures do not establish which model is more accurate.

The dataset does not contain human-verified sentiment labels.

## 5. Manual Spot Check

Six real tickets were manually reviewed and provisionally expected to be Neutral.

| Evaluation | Result |
|---|---:|
| Tickets reviewed | 6 |
| Horizon Labs matching provisional labels | 6 |
| Result | 6/6 |

This is a small preliminary spot check and should not be interpreted as representative real-world accuracy.

## 6. Model Selection

Horizon Labs was selected for the production implementation based on:

1. Better results on the 30-ticket synthetic evaluation.
2. Improved Neutral classification on the synthetic samples.
3. Model-card relevance to support tickets and factual requests.
4. Successful production inference testing.
5. Matching all six provisional labels in the manual spot check.

CardiffNLP is retained as the evaluation baseline and is not used by the production sentiment analyzer.

## 7. Implementation Architecture

```text
ai_engine/
└── sentiment/
    ├── __init__.py
    ├── sentiment_analyzer.py
    ├── models/
    │   ├── __init__.py
    │   └── horizon_sentiment.py
    └── evaluation/
        ├── __init__.py
        ├── cardiff_sentiment.py
        ├── test_sentiment_samples.py
        └── test_real_ticket_samples.py
```

The production entry point is `sentiment_analyzer.py`, which imports the selected Horizon Labs model.

The CardiffNLP implementation and evaluation scripts are kept separate from the production model.

## 8. Reproducing the Evaluation

Run the following commands from the project root with the virtual environment activated.

**Synthetic model comparison:**

```powershell
python -m ai_engine.sentiment.evaluation.test_sentiment_samples
```

**Real ticket spot check:**

```powershell
python -m ai_engine.sentiment.evaluation.test_real_ticket_samples
```

**Production inference test:**

```powershell
python -c "from ai_engine.sentiment.sentiment_analyzer import analyze_sentiment; print(analyze_sentiment('Please help me access my company email.'))"
```

## 9. Limitations and Future Validation

- The synthetic evaluation contains only 30 samples.
- The complete real dataset has no human-verified sentiment labels.
- Model agreement does not indicate prediction correctness.
- The six-ticket spot check is too small to establish general performance.
- Model scores are not calibrated probabilities.
- Representative human-labeled support tickets are required for a reliable real-world evaluation.

Further validation should include a representative sample of real support tickets labeled by human reviewers across all three sentiment categories.

## 10. Conclusion

Horizon Labs multilingual sentiment model has been selected for the current production implementation based on project-specific evaluation and its relevance to support-ticket text.

CardiffNLP remains available as the baseline for future comparisons. Real-world performance should be validated further using a representative human-labeled dataset.