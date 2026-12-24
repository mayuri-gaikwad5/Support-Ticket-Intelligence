"""Hybrid retrieval combining MiniLM dense search, BM25, and RRF.

This module is an isolated integration layer. It does not change the
production ticket-analysis pipeline or the existing retrieval algorithms.
"""

from ai_engine.knowledge_base.bm25_retriever import (
    retrieve_knowledge_base_issues_bm25,
)
from ai_engine.knowledge_base.retriever import retrieve_knowledge_base_issues
from ai_engine.knowledge_base.rrf_fusion import reciprocal_rank_fusion


CANDIDATE_POOL_SIZE = 10


def retrieve_hybrid_knowledge_base_issues(
    query,
    top_k=5,
    categories=None,
    rrf_k=60,
):
    """Return RRF-ranked candidates from dense and BM25 retrieval.

    Both retrievers receive the same query, category filter, and candidate
    depth. The original dense similarity and BM25 scores remain attached to
    each result for diagnostics; only RRF scores determine hybrid ordering.
    """
    if not query or not str(query).strip():
        raise ValueError("Query cannot be empty.")

    if (
        not isinstance(top_k, int)
        or isinstance(top_k, bool)
        or not 1 <= top_k <= 10
    ):
        raise ValueError("top_k must be between 1 and 10.")

    candidate_k = max(top_k, CANDIDATE_POOL_SIZE)

    dense_results = retrieve_knowledge_base_issues(
        query,
        top_k=candidate_k,
        categories=categories,
    )
    bm25_results = retrieve_knowledge_base_issues_bm25(
        query,
        top_k=candidate_k,
        categories=categories,
    )

    # Keep a common display field when a result is present only in BM25.
    normalized_bm25_results = []
    for result in bm25_results:
        item = dict(result)
        if not item.get("matched_query"):
            item["matched_query"] = item.get("query_text")
        item.setdefault("similarity_score", None)
        normalized_bm25_results.append(item)

    return reciprocal_rank_fusion(
        dense_results=dense_results,
        bm25_results=normalized_bm25_results,
        top_k=top_k,
        rrf_k=rrf_k,
    )
