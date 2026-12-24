
import pytest

from ai_engine.knowledge_base import pipeline


def make_bart(
    category="Technical Issue",
    status="classified",
    in_scope=True,
):
    return {
        "status": status,
        "predicted_category": category,
        "is_in_scope": in_scope,
    }


def make_gemini(
    category="Technical Issue",
    status="classified",
):
    return {
        "status": status,
        "primary_category": category,
        "secondary_categories": [],
        "identified_issues": ["Application error"],
        "reason": "Requires further review.",
    }


def setup_pipeline(
    monkeypatch,
    bart=None,
    gemini=None,
    results=None,
    team_result=None,
):
    bart = bart or make_bart()
    gemini = gemini or make_gemini()
    results = results if results is not None else []
    team_result = team_result or {"primary_team": "Backend Development"}

    monkeypatch.setattr(
        pipeline,
        "classify_ticket",
        lambda description: bart,
    )
    monkeypatch.setattr(
        pipeline,
        "classify_ticket_with_gemini",
        lambda description: gemini,
    )
    monkeypatch.setattr(
        pipeline,
        "recommend_teams",
        lambda **kwargs: team_result,
    )
    monkeypatch.setattr(
        pipeline,
        "retrieve_knowledge_base_issues",
        lambda description, top_k=5: results,
    )


def test_combine_classifications_when_models_match():
    result = pipeline.combine_classifications(
        make_bart(),
        make_gemini(),
    )

    assert result["classification_status"] == "matched"
    assert result["review_required"] is False
    assert result["comparison"]["primary_match"] is True


def test_combine_classifications_when_models_disagree():
    result = pipeline.combine_classifications(
        make_bart("Technical Issue"),
        make_gemini("Payment / Billing"),
    )

    assert result["classification_status"] == "disagreement"
    assert result["review_required"] is True
    assert result["comparison"]["primary_match"] is False


def test_combine_classifications_when_gemini_unavailable():
    result = pipeline.combine_classifications(
        make_bart(),
        make_gemini(status="unavailable"),
    )

    assert result["classification_status"] == "validation_unavailable"
    assert result["review_required"] is True


def test_combine_classifications_when_both_models_out_of_scope():
    result = pipeline.combine_classifications(
        make_bart(status="out_of_scope", in_scope=False),
        make_gemini(status="out_of_scope"),
    )

    assert result["classification_status"] == "out_of_scope"
    assert result["review_required"] is False


def test_combine_classifications_when_models_disagree_on_scope():
    result = pipeline.combine_classifications(
        make_bart(status="out_of_scope", in_scope=False),
        make_gemini(status="classified"),
    )

    assert result["classification_status"] == "disagreement"
    assert result["comparison"]["primary_match"] is False


def test_combine_classifications_when_gemini_requests_review():
    gemini = make_gemini(status="review")

    result = pipeline.combine_classifications(
        make_bart(),
        gemini,
    )

    assert result["classification_status"] == "review"
    assert result["review_required"] is True
    assert result["comparison"]["reason"] == gemini["reason"]


def test_returns_candidate_match_above_threshold(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{"similarity_score": 0.85}],
    )

    result = pipeline.analyze_knowledge_base_ticket(
        "Application login failure"
    )

    assert result["status"] == "candidate_match"
    assert result["top_similarity_score"] == 0.85
    assert result["similarity_threshold"] == 0.70
    assert result["team_recommendation_status"] == "available"


def test_returns_candidate_match_at_threshold(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{"similarity_score": 0.70}],
    )

    result = pipeline.analyze_knowledge_base_ticket(
        "Application login failure"
    )

    assert result["status"] == "candidate_match"


def test_returns_manual_review_below_threshold(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{"similarity_score": 0.65}],
    )

    result = pipeline.analyze_knowledge_base_ticket(
        "Application login failure"
    )

    assert result["status"] == "manual_review"
    assert result["top_similarity_score"] == 0.65
    assert result["results"] == []


def test_filters_each_below_threshold_candidate(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[
            {"issue_id": "KB-1", "similarity_score": 0.85},
            {"issue_id": "KB-2", "similarity_score": 0.69},
            {"issue_id": "KB-3", "similarity_score": 0.70},
            {"issue_id": "KB-4", "similarity_score": 0.42},
        ],
    )

    result = pipeline.analyze_knowledge_base_ticket(
        "Application login failure"
    )

    assert result["status"] == "candidate_match"
    assert [item["issue_id"] for item in result["results"]] == ["KB-1", "KB-3"]


def test_returns_no_candidates_when_retrieval_is_empty(monkeypatch):
    setup_pipeline(monkeypatch, results=[])

    result = pipeline.analyze_knowledge_base_ticket(
        "Application login failure"
    )

    assert result["status"] == "no_candidates"
    assert result["results"] == []


def test_returns_out_of_scope_without_retrieval(monkeypatch):
    bart = make_bart(status="out_of_scope", in_scope=False)
    gemini = make_gemini(status="out_of_scope")

    setup_pipeline(
        monkeypatch,
        bart=bart,
        gemini=gemini,
    )

    def unexpected_retrieval(*args, **kwargs):
        pytest.fail("Retrieval should not run for out-of-scope tickets.")

    monkeypatch.setattr(
        pipeline,
        "retrieve_knowledge_base_issues",
        unexpected_retrieval,
    )

    result = pipeline.analyze_knowledge_base_ticket(
        "Personal shopping request"
    )

    assert result["status"] == "out_of_scope"
    assert result["results"] == []


def test_returns_manual_review_when_models_disagree_on_scope(monkeypatch):
    bart = make_bart(status="out_of_scope", in_scope=False)
    gemini = make_gemini(status="classified")

    setup_pipeline(
        monkeypatch,
        bart=bart,
        gemini=gemini,
    )

    result = pipeline.analyze_knowledge_base_ticket(
        "Possible organizational support issue"
    )

    assert result["status"] == "manual_review"
    assert result["results"] == []


def test_continues_when_gemini_validation_raises_exception(monkeypatch):
    monkeypatch.setattr(
        pipeline,
        "classify_ticket",
        lambda description: make_bart(),
    )

    def raise_gemini_error(description):
        raise RuntimeError("Gemini unavailable")

    monkeypatch.setattr(
        pipeline,
        "classify_ticket_with_gemini",
        raise_gemini_error,
    )
    monkeypatch.setattr(
        pipeline,
        "recommend_teams",
        lambda **kwargs: pytest.fail(
            "Team recommendation should not run without classified Gemini output."
        ),
    )
    monkeypatch.setattr(
        pipeline,
        "retrieve_knowledge_base_issues",
        lambda description, top_k=5: [{"similarity_score": 0.82}],
    )

    result = pipeline.analyze_knowledge_base_ticket(
        "Application login failure"
    )

    assert result["status"] == "candidate_match"
    assert (
        result["classification"]["classification_status"]
        == "validation_unavailable"
    )
    assert result["team_recommendation_status"] == "unavailable"


def test_team_recommendation_failure_does_not_stop_analysis(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{"similarity_score": 0.82}],
    )

    def raise_team_error(**kwargs):
        raise RuntimeError("Team recommendation unavailable")

    monkeypatch.setattr(
        pipeline,
        "recommend_teams",
        raise_team_error,
    )

    result = pipeline.analyze_knowledge_base_ticket(
        "Application login failure"
    )

    assert result["status"] == "candidate_match"
    assert result["team_recommendation"] is None
    assert result["team_recommendation_status"] == "unavailable"



def test_dense_mode_remains_default(monkeypatch):
    monkeypatch.delenv("KNOWLEDGE_RETRIEVAL_MODE", raising=False)
    setup_pipeline(monkeypatch, results=[{"similarity_score": 0.82}])

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["retrieval_mode"] == "dense"
    assert result["status"] == "candidate_match"
    assert result["top_similarity_score"] == 0.82


def test_hybrid_mode_keeps_bm25_only_candidates_discovery_only(monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_RETRIEVAL_MODE", "hybrid")
    setup_pipeline(monkeypatch)
    hybrid_results = [
        {
            "issue_id": "DENSE-1",
            "similarity_score": 0.82,
            "rrf_score": 0.03,
            "verification_status": "verified",
        },
        {
            "issue_id": "BM25-ONLY-1",
            "similarity_score": None,
            "bm25_score": 4.2,
            "rrf_score": 0.02,
            "verification_status": "verified",
        },
        {
            "issue_id": "DENSE-LOW-1",
            "similarity_score": 0.62,
            "rrf_score": 0.01,
            "verification_status": "verified",
        },
    ]
    monkeypatch.setattr(
        pipeline,
        "retrieve_hybrid_knowledge_base_issues",
        lambda description, top_k=5: hybrid_results,
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["retrieval_mode"] == "hybrid"
    assert result["status"] == "candidate_match"
    assert result["top_rrf_score"] == 0.03
    assert [item["issue_id"] for item in result["results"]] == [
        "DENSE-1", "BM25-ONLY-1", "DENSE-LOW-1"
    ]
    assert result["results"][0]["guidance_eligible"] is True
    assert result["results"][1]["guidance_eligible"] is False
    assert result["results"][1]["relevance_status"] == "discovery_only"
    assert result["results"][2]["guidance_eligible"] is False


def test_hybrid_without_dense_threshold_match_requires_manual_review(monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_RETRIEVAL_MODE", "hybrid")
    setup_pipeline(monkeypatch)
    monkeypatch.setattr(
        pipeline,
        "retrieve_hybrid_knowledge_base_issues",
        lambda description, top_k=5: [
            {"issue_id": "BM25-ONLY", "similarity_score": None, "rrf_score": 0.03}
        ],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["status"] == "manual_review"
    assert result["results"][0]["guidance_eligible"] is False


def test_invalid_retrieval_mode_fails_clearly(monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_RETRIEVAL_MODE", "unknown")
    setup_pipeline(monkeypatch, results=[{"similarity_score": 0.82}])

    with pytest.raises(ValueError, match="KNOWLEDGE_RETRIEVAL_MODE"):
        pipeline.analyze_knowledge_base_ticket("Application login failure")
