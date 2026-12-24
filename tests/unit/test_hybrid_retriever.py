import pytest

from ai_engine.knowledge_base import hybrid_retriever


def test_calls_dense_and_bm25_with_same_query_categories_and_candidate_depth(monkeypatch):
    calls = {}

    def fake_dense(query, top_k=5, categories=None):
        calls["dense"] = (query, top_k, categories)
        return [
            {
                "issue_id": "KB-1",
                "issue_title": "Login failure",
                "similarity_score": 0.81,
                "verification_status": "verified",
            }
        ]

    def fake_bm25(query, top_k=5, categories=None):
        calls["bm25"] = (query, top_k, categories)
        return [
            {
                "issue_id": "KB-1",
                "issue_title": "Login failure",
                "bm25_score": 7.2,
                "verification_status": "verified",
            }
        ]

    monkeypatch.setattr(
        hybrid_retriever,
        "retrieve_knowledge_base_issues",
        fake_dense,
    )
    monkeypatch.setattr(
        hybrid_retriever,
        "retrieve_knowledge_base_issues_bm25",
        fake_bm25,
    )

    results = hybrid_retriever.retrieve_hybrid_knowledge_base_issues(
        "Cannot sign in",
        top_k=5,
        categories=["Account / Authentication"],
    )

    expected_call = (
        "Cannot sign in",
        hybrid_retriever.CANDIDATE_POOL_SIZE,
        ["Account / Authentication"],
    )
    assert calls == {"dense": expected_call, "bm25": expected_call}
    assert len(results) == 1
    assert results[0]["issue_id"] == "KB-1"
    assert results[0]["similarity_score"] == 0.81
    assert results[0]["bm25_score"] == 7.2
    assert results[0]["verification_status"] == "verified"
    assert results[0]["retrieval_sources"] == ["dense", "bm25"]
    assert results[0]["dense_rank"] == 1
    assert results[0]["bm25_rank"] == 1
    assert results[0]["rrf_score"] == pytest.approx(2 / 61)


def test_candidate_pool_is_at_least_requested_top_k(monkeypatch):
    received = []

    def fake_retriever(query, top_k=5, categories=None):
        received.append(top_k)
        return []

    monkeypatch.setattr(
        hybrid_retriever,
        "retrieve_knowledge_base_issues",
        fake_retriever,
    )
    monkeypatch.setattr(
        hybrid_retriever,
        "retrieve_knowledge_base_issues_bm25",
        fake_retriever,
    )

    result = hybrid_retriever.retrieve_hybrid_knowledge_base_issues(
        "Payment failed",
        top_k=8,
    )

    assert received == [hybrid_retriever.CANDIDATE_POOL_SIZE] * 2
    assert result == []


def test_bm25_only_results_receive_matched_query_for_display(monkeypatch):
    monkeypatch.setattr(
        hybrid_retriever,
        "retrieve_knowledge_base_issues",
        lambda query, top_k=5, categories=None: [],
    )
    monkeypatch.setattr(
        hybrid_retriever,
        "retrieve_knowledge_base_issues_bm25",
        lambda query, top_k=5, categories=None: [
            {
                "issue_id": "KB-BM25",
                "issue_title": "Payment declined",
                "query_text": "Card payment declined at checkout",
                "bm25_score": 3.5,
                "verification_status": "draft",
            }
        ],
    )

    results = hybrid_retriever.retrieve_hybrid_knowledge_base_issues(
        "Card declined",
    )

    assert len(results) == 1
    assert results[0]["matched_query"] == "Card payment declined at checkout"
    assert results[0]["bm25_score"] == 3.5
    assert results[0]["similarity_score"] is None
    assert results[0]["verification_status"] == "draft"
    assert results[0]["retrieval_sources"] == ["bm25"]


@pytest.mark.parametrize("query", ["", "   ", None])
def test_rejects_empty_query(query):
    with pytest.raises(ValueError, match="Query cannot be empty"):
        hybrid_retriever.retrieve_hybrid_knowledge_base_issues(query)


@pytest.mark.parametrize("top_k", [0, -1, 11, 1.5, "5", None, True])
def test_rejects_invalid_top_k(top_k):
    with pytest.raises(ValueError, match="top_k must be between 1 and 10"):
        hybrid_retriever.retrieve_hybrid_knowledge_base_issues(
            "Application issue",
            top_k=top_k,
        )
