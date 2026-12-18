# Retrieval Model Evaluation

## 1. Objective

Evaluate the semantic retrieval performance of the Sentence Transformer embedding model and compare it with a Cross-Encoder reranking approach.

## 2. Evaluation Dataset

- Evaluation queries: 7
- Candidate pairs: 35
- Candidates per query: 5
- Fully relevant (grade 2): 10
- Partially relevant (grade 1): 14
- Irrelevant (grade 0): 11

Relevance labels were assigned through manual inspection. They represent initial evaluation judgments, not independently verified ground truth.

## 3. Models Evaluated

**Baseline:** `sentence-transformers/all-MiniLM-L6-v2`

- Generates 384-dimensional embeddings.
- Uses cosine similarity to retrieve the top 5 historical tickets.

**Reranker:** `cross-encoder/ms-marco-MiniLM-L-6-v2`

- Scores each query-ticket pair together.
- Reranks the five candidates retrieved by the baseline model.
- Does not independently retrieve additional tickets.

## 4. Evaluation Metrics

- Precision@5: Fraction of the five candidates labelled fully relevant (grade 2).
- nDCG@5: Measures ranking quality using graded relevance labels (2, 1, 0).
- Top-1 relevant rate: Fraction of queries whose first result is fully relevant.

## 5. Results

| Metric | Embedding Retriever | Cross-Encoder |
|---|---:|---:|
| Mean Precision@5 | 0.2857 | 0.2857 |
| Mean nDCG@5 | 0.7971 | 0.8359 |
| Top-1 Relevant Rate | 0.2857 | 0.4286 |

## 6. Observations

1. Both approaches achieved the same mean Precision@5.
2. Cross-Encoder reranking improved mean nDCG@5 from 0.7971 to 0.8359.
3. Top-1 relevant rate increased from 28.57% to 42.86%.
4. The printer query improved in its top-ranked result.
5. VPN and account-lockout queries still lacked fully relevant top results.
6. Unrelated queries did not produce fully relevant candidates, although one partially related result appeared for the conference-room query.

## 7. Limitations

- Only seven queries were evaluated.
- Relevance judgments were manually assigned.
- The query set is not sufficient to represent all real-world support ticket variations.
- Similarity and Cross-Encoder scores are not calibrated probabilities.
- Reranking cannot recover relevant tickets absent from the initial candidate set.
- Performance on unseen tickets remains unverified.

## 8. Conclusion and Decision

Cross-Encoder reranking showed a promising improvement in ranking quality and top-result relevance, but did not improve Precision@5.

It will be retained as an experimental component for further testing. Production integration is deferred until evaluation on a larger and more representative query set.

The Sentence Transformer remains the baseline retrieval component.
