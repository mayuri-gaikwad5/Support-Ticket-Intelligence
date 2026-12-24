import pytest

from ai_engine.knowledge_base.rrf_fusion import (
    DEFAULT_RRF_K,
    reciprocal_rank_fusion,
)


def item(issue_id, **extra):
    return {"issue_id": issue_id, **extra}


def test_fuses_results_present_in_both_rankings():
    dense = [item("A"), item("B"), item("C")]
    bm25 = [item("B"), item("A"), item("D")]

    results = reciprocal_rank_fusion(dense, bm25, top_k=4)

    assert [result["issue_id"] for result in results] == ["A", "B", "C", "D"]
    assert results[0]["rrf_score"] == pytest.approx(
        1 / (DEFAULT_RRF_K + 1) + 1 / (DEFAULT_RRF_K + 2)
    )
    assert results[0]["dense_rank"] == 1
    assert results[0]["bm25_rank"] == 2
    assert results[0]["retrieval_sources"] == ["dense", "bm25"]


def test_result_ranked_well_by_both_retrievers_gets_fused_boost():
    dense = [item("shared"), item("dense-only")]
    bm25 = [item("shared"), item("bm25-only")]

    results = reciprocal_rank_fusion(dense, bm25)

    assert results[0]["issue_id"] == "shared"
    assert results[0]["retrieval_sources"] == ["dense", "bm25"]


def test_preserves_verification_and_source_metadata():
    dense = [
        item(
            "RES-7",
            verification_status="verified",
            source_ticket_id="TKT-7",
            source_resolution_id=7,
        )
    ]
    bm25 = [item("RES-7", query_type="verified_resolution", category="Account / Authentication")]

    result = reciprocal_rank_fusion(dense, bm25)[0]

    assert result["verification_status"] == "verified"
    assert result["source_ticket_id"] == "TKT-7"
    assert result["source_resolution_id"] == 7
    assert result["query_type"] == "verified_resolution"
    assert result["category"] == "Account / Authentication"


def test_does_not_mutate_input_results():
    dense = [item("A", rank=1)]
    bm25 = [item("B", rank=1)]

    reciprocal_rank_fusion(dense, bm25)

    assert dense == [item("A", rank=1)]
    assert bm25 == [item("B", rank=1)]


def test_duplicate_issue_in_one_ranking_counts_only_first_occurrence():
    dense = [item("A"), item("A"), item("B")]
    results = reciprocal_rank_fusion(dense, [])

    result_a = next(result for result in results if result["issue_id"] == "A")
    assert result_a["dense_rank"] == 1
    assert result_a["rrf_score"] == pytest.approx(1 / (DEFAULT_RRF_K + 1))


def test_handles_empty_rankings():
    assert reciprocal_rank_fusion([], []) == []
    assert reciprocal_rank_fusion([item("A")], []) [0]["issue_id"] == "A"


@pytest.mark.parametrize("top_k", [0, -1, 11, 1.5, True, None])
def test_rejects_invalid_top_k(top_k):
    with pytest.raises(ValueError, match="top_k must be between 1 and 10"):
        reciprocal_rank_fusion([], [], top_k=top_k)


@pytest.mark.parametrize("rrf_k", [0, -1, 1.5, True, None])
def test_rejects_invalid_rrf_k(rrf_k):
    with pytest.raises(ValueError, match="rrf_k must be a positive integer"):
        reciprocal_rank_fusion([], [], rrf_k=rrf_k)


def test_rejects_results_without_issue_id():
    with pytest.raises(ValueError, match="issue_id"):
        reciprocal_rank_fusion([{"issue_title": "Missing identifier"}], [])
