"""Reciprocal Rank Fusion for combining dense and BM25 retrieval rankings.

This module is intentionally independent of database access and production
pipeline wiring. It accepts already-ranked result lists and preserves their
source metadata while combining rankings.
"""

from copy import deepcopy


DEFAULT_RRF_K = 60


def reciprocal_rank_fusion(
    dense_results,
    bm25_results,
    top_k=5,
    rrf_k=DEFAULT_RRF_K,
):
    """Fuse dense and BM25 rankings using Reciprocal Rank Fusion.

    The order of each input list is authoritative: the first item has rank 1.
    Duplicate issue IDs within one input list count only at their first
    occurrence. Metadata from both retrievers is retained where available.
    """
    if not isinstance(top_k, int) or isinstance(top_k, bool) or not 1 <= top_k <= 10:
        raise ValueError("top_k must be between 1 and 10.")

    if not isinstance(rrf_k, int) or isinstance(rrf_k, bool) or rrf_k < 1:
        raise ValueError("rrf_k must be a positive integer.")

    fused = {}

    for source_name, results in (
        ("dense", dense_results or []),
        ("bm25", bm25_results or []),
    ):
        seen_in_source = set()

        for rank, result in enumerate(results, start=1):
            if not isinstance(result, dict):
                raise ValueError("Each retrieval result must be a dictionary.")

            issue_id = result.get("issue_id")
            if issue_id is None or not str(issue_id).strip():
                raise ValueError("Every retrieval result must have an issue_id.")

            issue_id = str(issue_id)
            if issue_id in seen_in_source:
                continue
            seen_in_source.add(issue_id)

            if issue_id not in fused:
                fused[issue_id] = deepcopy(result)
                fused[issue_id]["rrf_score"] = 0.0
                fused[issue_id]["retrieval_sources"] = []
                fused[issue_id]["dense_rank"] = None
                fused[issue_id]["bm25_rank"] = None
            else:
                # Keep the first non-empty value for each metadata field while
                # allowing the second retriever to fill fields the first lacks.
                for key, value in result.items():
                    if key not in fused[issue_id] or fused[issue_id][key] in (None, ""):
                        fused[issue_id][key] = deepcopy(value)

            fused[issue_id]["rrf_score"] += 1.0 / (rrf_k + rank)
            fused[issue_id][f"{source_name}_rank"] = rank
            fused[issue_id]["retrieval_sources"].append(source_name)

    ranked = sorted(
        fused.values(),
        key=lambda item: item["rrf_score"],
        reverse=True,
    )[:top_k]

    for final_rank, result in enumerate(ranked, start=1):
        result["rank"] = final_rank
        result["rrf_score"] = float(result["rrf_score"])

    return ranked
