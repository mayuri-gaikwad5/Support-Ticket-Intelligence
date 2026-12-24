"""Run a read-only BM25 baseline using the dense baseline's labelled queries.

Run from the repository root:
    python -m tests.evaluation.run_bm25_retrieval_baseline

Uses the same dataset and top-10 cutoff as the MiniLM dense baseline.
BM25 scores are lexical ranking scores and are not comparable to cosine
similarity scores or the dense retriever's 0.70 threshold.
"""

import csv
import json
from pathlib import Path

from ai_engine.knowledge_base.bm25_retriever import (
    retrieve_knowledge_base_issues_bm25,
)


DATASET_PATH = Path(__file__).with_name("dense_retrieval_baseline.csv")
TOP_K_VALUES = (1, 3, 5, 10)


def load_dataset():
    with DATASET_PATH.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    required = {"query_id", "query_text", "expected_issue_id", "notes"}
    if not rows:
        raise ValueError(f"Evaluation dataset is empty: {DATASET_PATH}")

    missing = required.difference(rows[0].keys())
    if missing:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing)}")

    for row in rows:
        for field in required:
            if not row[field].strip():
                raise ValueError(
                    f"Empty value for '{field}' in query {row.get('query_id')}"
                )

    return rows


def evaluate_query(row):
    retrieved = retrieve_knowledge_base_issues_bm25(
        row["query_text"],
        top_k=10,
    )
    expected_id = row["expected_issue_id"]

    expected_rank = next(
        (
            index
            for index, item in enumerate(retrieved, start=1)
            if str(item.get("issue_id")) == expected_id
        ),
        None,
    )

    return {
        "query_id": row["query_id"],
        "expected_issue_id": expected_id,
        "expected_rank": expected_rank,
        "expected_found_in_top_10": expected_rank is not None,
        "expected_found_in_top_5": expected_rank is not None and expected_rank <= 5,
        "expected_found_in_top_3": expected_rank is not None and expected_rank <= 3,
        "expected_found_at_rank_1": expected_rank == 1,
        "expected_reciprocal_rank": 1 / expected_rank if expected_rank else 0.0,
        "expected_bm25_score": (
            float(retrieved[expected_rank - 1]["bm25_score"])
            if expected_rank is not None
            else None
        ),
        "top_10": [
            {
                "rank": index,
                "issue_id": str(item.get("issue_id")),
                "issue_title": item.get("issue_title"),
                "query_type": item.get("query_type"),
                "verification_status": item.get("verification_status"),
                "bm25_score": float(item["bm25_score"]),
            }
            for index, item in enumerate(retrieved, start=1)
        ],
        "notes": row["notes"],
    }


def main():
    dataset = load_dataset()
    results = [evaluate_query(row) for row in dataset]
    total = len(results)

    summary = {
        "retrieval_mode": "BM25 lexical retrieval (rank-bm25 BM25Okapi)",
        "algorithm": "BM25Okapi",
        "evaluation_query_count": total,
        "metrics": {
            f"hit_rate_at_{k}": sum(
                bool(result["expected_rank"] and result["expected_rank"] <= k)
                for result in results
            ) / total
            for k in TOP_K_VALUES
        },
        "mean_reciprocal_rank_at_10": sum(
            result["expected_reciprocal_rank"] for result in results
        ) / total,
        "queries": results,
        "evaluation_warning": (
            "Exploratory baseline only: this dataset contains two queries for "
            "one known verified resolution and is not statistically representative. "
            "Compare ranking metrics with the dense baseline, but do not compare "
            "raw BM25 scores with cosine similarity scores."
        ),
    }

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
