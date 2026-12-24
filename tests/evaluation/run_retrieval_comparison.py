"""Compare dense, BM25, and RRF hybrid retrieval on identical labelled queries.

Run from the repository root:
    python -m tests.evaluation.run_retrieval_comparison

Read-only evaluation: no database records, embeddings, or production settings
are modified. All methods use the same CSV queries and top-10 cutoff.
"""

import csv
import json
from pathlib import Path

from ai_engine.knowledge_base.bm25_retriever import (
    retrieve_knowledge_base_issues_bm25,
)
from ai_engine.knowledge_base.hybrid_retriever import (
    retrieve_hybrid_knowledge_base_issues,
)
from ai_engine.knowledge_base.retriever import retrieve_knowledge_base_issues


DATASET_PATH = Path(__file__).with_name("dense_retrieval_baseline.csv")
TOP_K_VALUES = (1, 3, 5, 10)
EVALUATION_TOP_K = 10


def load_dataset():
    with DATASET_PATH.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    required = {"query_id", "query_text", "expected_issue_id", "notes"}
    if not rows:
        raise ValueError(f"Evaluation dataset is empty: {DATASET_PATH}")

    missing = required.difference(rows[0].keys())
    if missing:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing)}")

    seen_query_ids = set()
    for row in rows:
        for field in required:
            if not row[field] or not row[field].strip():
                raise ValueError(
                    f"Empty value for '{field}' in query {row.get('query_id')}"
                )
        if row["query_id"] in seen_query_ids:
            raise ValueError(f"Duplicate query_id: {row['query_id']}")
        seen_query_ids.add(row["query_id"])

    return rows


def find_expected(retrieved, expected_issue_id):
    for rank, item in enumerate(retrieved, start=1):
        if str(item.get("issue_id")) == expected_issue_id:
            return rank, item
    return None, None


def summarize_method(method_name, query_results):
    total = len(query_results)
    reciprocal_ranks = [
        result["reciprocal_rank_at_10"] for result in query_results
    ]

    return {
        "retrieval_method": method_name,
        "evaluation_query_count": total,
        "metrics": {
            f"hit_rate_at_{k}": sum(
                result["expected_rank"] is not None
                and result["expected_rank"] <= k
                for result in query_results
            ) / total
            for k in TOP_K_VALUES
        },
        "mean_reciprocal_rank_at_10": sum(reciprocal_ranks) / total,
        "queries": query_results,
    }


def evaluate():
    dataset = load_dataset()
    per_method = {"dense": [], "bm25": [], "hybrid": []}

    for row in dataset:
        query = row["query_text"]
        expected_id = row["expected_issue_id"]

        # Identical query text and top-10 cutoff for all three methods.
        dense = retrieve_knowledge_base_issues(query, top_k=EVALUATION_TOP_K)
        bm25 = retrieve_knowledge_base_issues_bm25(
            query, top_k=EVALUATION_TOP_K
        )
        hybrid = retrieve_hybrid_knowledge_base_issues(
            query, top_k=EVALUATION_TOP_K
        )

        for method_name, retrieved in (
            ("dense", dense),
            ("bm25", bm25),
            ("hybrid", hybrid),
        ):
            expected_rank, expected_item = find_expected(retrieved, expected_id)
            query_result = {
                "query_id": row["query_id"],
                "expected_issue_id": expected_id,
                "expected_rank": expected_rank,
                "reciprocal_rank_at_10": (
                    1.0 / expected_rank if expected_rank is not None else 0.0
                ),
                "expected_found_in_top_10": expected_rank is not None,
                "expected_item_scores": (
                    {
                        "similarity_score": expected_item.get("similarity_score"),
                        "bm25_score": expected_item.get("bm25_score"),
                        "rrf_score": expected_item.get("rrf_score"),
                        "dense_rank": expected_item.get("dense_rank"),
                        "bm25_rank": expected_item.get("bm25_rank"),
                        "retrieval_sources": expected_item.get("retrieval_sources"),
                    }
                    if expected_item is not None
                    else None
                ),
                "top_10": [
                    {
                        "rank": rank,
                        "issue_id": str(item.get("issue_id")),
                        "issue_title": item.get("issue_title"),
                        "verification_status": item.get("verification_status"),
                        "similarity_score": item.get("similarity_score"),
                        "bm25_score": item.get("bm25_score"),
                        "rrf_score": item.get("rrf_score"),
                        "dense_rank": item.get("dense_rank"),
                        "bm25_rank": item.get("bm25_rank"),
                    }
                    for rank, item in enumerate(retrieved, start=1)
                ],
                "notes": row["notes"],
            }
            per_method[method_name].append(query_result)

    return {
        "evaluation": "Dense vs BM25 vs RRF hybrid retrieval",
        "dataset": DATASET_PATH.name,
        "evaluation_query_count": len(dataset),
        "cutoff": EVALUATION_TOP_K,
        "methods": {
            name: summarize_method(name, results)
            for name, results in per_method.items()
        },
        "comparison_warning": (
            "The dataset currently contains two queries for one known verified "
            "resolution. Results are exploratory, not statistically representative. "
            "Compare hit-rate and MRR ranking metrics; do not compare raw BM25, "
            "cosine similarity, and RRF scores with one another."
        ),
    }


def main():
    print(json.dumps(evaluate(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
