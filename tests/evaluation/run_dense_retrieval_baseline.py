"""Run a read-only baseline evaluation of the current MiniLM dense retriever.

Run from the repository root:
    python -m tests.evaluation.run_dense_retrieval_baseline

This script does not modify the database, embeddings, model, or retrieval settings.
The initial dataset is intentionally small and exploratory; expand it with
independently labelled queries before treating the metrics as representative.
"""

import csv
import json
from pathlib import Path

from ai_engine.knowledge_base.retriever import retrieve_knowledge_base_issues


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = Path(__file__).with_name("dense_retrieval_baseline.csv")
TOP_K_VALUES = (1, 3, 5, 10)
CURRENT_SIMILARITY_THRESHOLD = 0.70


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
    retrieved = retrieve_knowledge_base_issues(row["query_text"], top_k=10)
    expected_id = row["expected_issue_id"]

    matching_ranks = [
        index
        for index, item in enumerate(retrieved, start=1)
        if str(item.get("issue_id")) == expected_id
    ]
    expected_rank = matching_ranks[0] if matching_ranks else None
    top_score = (
        float(retrieved[0]["similarity_score"])
        if retrieved
        else None
    )
    expected_score = (
        float(retrieved[expected_rank - 1]["similarity_score"])
        if expected_rank is not None
        else None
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
        "expected_similarity_score": expected_score,
        "top_similarity_score": top_score,
        "top_score_passes_current_0_70_threshold": (
            top_score is not None
            and top_score >= CURRENT_SIMILARITY_THRESHOLD
        ),
        "top_10": [
            {
                "rank": index,
                "issue_id": str(item.get("issue_id")),
                "issue_title": item.get("issue_title"),
                "query_type": item.get("query_type"),
                "verification_status": item.get("verification_status"),
                "similarity_score": float(item["similarity_score"]),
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
        "retrieval_mode": "MiniLM dense cosine similarity (current production retriever)",
        "model": "sentence-transformers/all-MiniLM-L6-v2",
        "embedding_dimensions": 384,
        "current_similarity_threshold": CURRENT_SIMILARITY_THRESHOLD,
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
        "top_score_threshold_pass_rate": sum(
            result["top_score_passes_current_0_70_threshold"]
            for result in results
        ) / total,
        "queries": results,
        "evaluation_warning": (
            "Exploratory baseline only: this initial dataset contains two "
            "queries for one known verified resolution and is not statistically "
            "representative. Add independently authored, labelled queries across "
            "multiple issue categories before drawing broad conclusions."
        ),
    }

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
