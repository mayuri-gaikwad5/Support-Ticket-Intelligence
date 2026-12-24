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
        "retrieve_hybrid_knowledge_base_issues",
        lambda description, top_k=5: results,
    )


def test_combine_classifications_when_models_match():
    result = pipeline.combine_classifications(make_bart(), make_gemini())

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
    result = pipeline.combine_classifications(make_bart(), gemini)

    assert result["classification_status"] == "review"
    assert result["review_required"] is True
    assert result["comparison"]["reason"] == gemini["reason"]


def test_hybrid_returns_candidate_match_when_dense_threshold_is_met(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "RES-1",
            "query_type": "verified_resolution",
            "verification_status": "verified",
            "source_ticket_id": "TKT-1",
            "source_resolution_id": 1,
            "resolution_steps": "Verified resolution steps",
            "similarity_score": 0.85,
            "rrf_score": 0.032,
        }],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["retrieval_mode"] == "hybrid"
    assert result["status"] == "candidate_match"
    assert result["top_rrf_score"] == 0.032
    assert result["similarity_threshold"] == 0.70
    assert result["results"][0]["guidance_eligible"] is True
    assert result["team_recommendation_status"] == "available"


def test_hybrid_keeps_candidate_at_dense_threshold_eligible(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "RES-1",
            "query_type": "verified_resolution",
            "verification_status": "verified",
            "source_ticket_id": "TKT-1",
            "source_resolution_id": 1,
            "resolution_steps": "Verified resolution steps",
            "similarity_score": 0.70,
            "rrf_score": 0.03,
        }],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["status"] == "candidate_match"
    assert result["results"][0]["guidance_eligible"] is True


def test_hybrid_keeps_below_threshold_candidate_discovery_only(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "RES-LOW",
            "similarity_score": 0.65,
            "rrf_score": 0.025,
        }],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["status"] == "manual_review"
    assert result["results"][0]["guidance_eligible"] is False
    assert result["results"][0]["relevance_status"] == "discovery_only"


def test_hybrid_filters_guidance_but_preserves_candidate_ranking(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[
            {
                "issue_id": "KB-1",
                "query_type": "verified_resolution",
                "verification_status": "verified",
                "source_ticket_id": "TKT-1",
                "source_resolution_id": 1,
                "similarity_score": 0.85,
                "rrf_score": 0.04,
            },
            {"issue_id": "KB-2", "similarity_score": 0.69, "rrf_score": 0.03},
            {
                "issue_id": "KB-3",
                "query_type": "verified_resolution",
                "verification_status": "verified",
                "source_ticket_id": "TKT-3",
                "source_resolution_id": 3,
                "similarity_score": 0.70,
                "rrf_score": 0.02,
            },
            {"issue_id": "KB-4", "similarity_score": 0.42, "rrf_score": 0.01},
        ],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["status"] == "candidate_match"
    assert [item["issue_id"] for item in result["results"]] == [
        "KB-1", "KB-2", "KB-3", "KB-4"
    ]
    assert [
        item["issue_id"] for item in result["results"]
        if item["guidance_eligible"]
    ] == ["KB-1", "KB-3"]


def test_hybrid_returns_no_candidates_when_retrieval_is_empty(monkeypatch):
    setup_pipeline(monkeypatch, results=[])

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["status"] == "no_candidates"
    assert result["retrieval_mode"] == "hybrid"
    assert result["results"] == []


def test_out_of_scope_ticket_skips_hybrid_retrieval(monkeypatch):
    setup_pipeline(
        monkeypatch,
        bart=make_bart(status="out_of_scope", in_scope=False),
        gemini=make_gemini(status="out_of_scope"),
    )

    def unexpected_retrieval(*args, **kwargs):
        pytest.fail("Hybrid retrieval must not run for out-of-scope tickets.")

    monkeypatch.setattr(
        pipeline,
        "retrieve_hybrid_knowledge_base_issues",
        unexpected_retrieval,
    )

    result = pipeline.analyze_knowledge_base_ticket("Personal shopping request")

    assert result["status"] == "out_of_scope"
    assert result["results"] == []


def test_scope_disagreement_skips_hybrid_retrieval(monkeypatch):
    setup_pipeline(
        monkeypatch,
        bart=make_bart(status="out_of_scope", in_scope=False),
        gemini=make_gemini(status="classified"),
    )

    result = pipeline.analyze_knowledge_base_ticket(
        "Possible organizational support issue"
    )

    assert result["status"] == "manual_review"
    assert result["results"] == []


def test_hybrid_continues_when_gemini_validation_raises(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "RES-1",
            "query_type": "verified_resolution",
            "verification_status": "verified",
            "source_ticket_id": "TKT-1",
            "source_resolution_id": 1,
            "resolution_steps": "Verified resolution steps",
            "similarity_score": 0.82,
            "rrf_score": 0.03,
        }],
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
            "Team recommendation must not run without classified Gemini output."
        ),
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["status"] == "candidate_match"
    assert result["classification"]["classification_status"] == "validation_unavailable"
    assert result["team_recommendation_status"] == "unavailable"


def test_team_recommendation_failure_does_not_stop_hybrid_analysis(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "RES-1",
            "query_type": "verified_resolution",
            "verification_status": "verified",
            "source_ticket_id": "TKT-1",
            "source_resolution_id": 1,
            "resolution_steps": "Verified resolution steps",
            "similarity_score": 0.82,
            "rrf_score": 0.03,
        }],
    )

    def raise_team_error(**kwargs):
        raise RuntimeError("Team recommendation unavailable")

    monkeypatch.setattr(pipeline, "recommend_teams", raise_team_error)

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["status"] == "candidate_match"
    assert result["team_recommendation"] is None
    assert result["team_recommendation_status"] == "unavailable"


def test_bm25_only_candidate_is_discovery_only(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "BM25-ONLY",
            "similarity_score": None,
            "bm25_score": 4.2,
            "rrf_score": 0.03,
        }],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["status"] == "manual_review"
    assert result["results"][0]["guidance_eligible"] is False
    assert result["results"][0]["relevance_status"] == "discovery_only"


def test_hybrid_candidate_without_dense_threshold_match_requires_manual_review(
    monkeypatch,
):
    setup_pipeline(
        monkeypatch,
        results=[
            {
                "issue_id": "BM25-ONLY",
                "similarity_score": None,
                "rrf_score": 0.03,
            },
            {
                "issue_id": "DENSE-LOW",
                "similarity_score": 0.62,
                "rrf_score": 0.02,
            },
        ],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")

    assert result["status"] == "manual_review"
    assert all(not item["guidance_eligible"] for item in result["results"])


def test_draft_candidate_above_threshold_exposes_unverified_guidance(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "DRAFT-1",
            "query_type": "client_variation",
            "verification_status": "Draft",
            "resolution_steps": "Unapproved draft instructions",
            "similarity_score": 0.92,
            "rrf_score": 0.04,
        }],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")
    candidate = result["results"][0]

    assert result["status"] == "candidate_match"
    assert candidate["guidance_eligible"] is True
    assert candidate["relevance_status"] == "dense_threshold_met"
    assert candidate["verification_status"] == "Draft"
    assert candidate["resolution_steps"] == "Unapproved draft instructions"


def test_draft_candidate_at_threshold_exposes_unverified_guidance(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "DRAFT-AT-THRESHOLD",
            "query_type": "client_variation",
            "verification_status": "Draft",
            "resolution_steps": "Draft instructions",
            "similarity_score": 0.70,
            "rrf_score": 0.03,
        }],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")
    candidate = result["results"][0]

    assert result["status"] == "candidate_match"
    assert candidate["guidance_eligible"] is True
    assert candidate["resolution_steps"] == "Draft instructions"


def test_draft_candidate_below_threshold_hides_resolution_steps(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "DRAFT-LOW",
            "query_type": "client_variation",
            "verification_status": "Draft",
            "resolution_steps": "Below-threshold draft instructions",
            "similarity_score": 0.69,
            "rrf_score": 0.03,
        }],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")
    candidate = result["results"][0]

    assert result["status"] == "manual_review"
    assert candidate["guidance_eligible"] is False
    assert candidate["relevance_status"] == "discovery_only"
    assert "resolution_steps" not in candidate


def test_draft_candidate_without_dense_score_does_not_bypass_threshold(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "DRAFT-BM25-ONLY",
            "query_type": "client_variation",
            "verification_status": "Draft",
            "resolution_steps": "Draft instructions",
            "similarity_score": None,
            "bm25_score": 4.2,
            "rrf_score": 0.03,
        }],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")
    candidate = result["results"][0]

    assert result["status"] == "manual_review"
    assert candidate["guidance_eligible"] is False
    assert candidate["relevance_status"] == "discovery_only"
    assert "resolution_steps" not in candidate


def test_below_threshold_verified_candidate_hides_resolution_steps(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "RES-LOW",
            "query_type": "verified_resolution",
            "verification_status": "verified",
            "source_ticket_id": "TKT-LOW",
            "source_resolution_id": 2,
            "resolution_steps": "Verified but weakly matched steps",
            "similarity_score": 0.69,
            "rrf_score": 0.03,
        }],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")
    candidate = result["results"][0]

    assert candidate["guidance_eligible"] is False
    assert candidate["relevance_status"] == "discovery_only"
    assert "resolution_steps" not in candidate


def test_verified_candidate_above_threshold_retains_resolution_steps(monkeypatch):
    setup_pipeline(
        monkeypatch,
        results=[{
            "issue_id": "RES-1",
            "query_type": "verified_resolution",
            "verification_status": "verified",
            "source_ticket_id": "TKT-1",
            "source_resolution_id": 1,
            "resolution_steps": "Approved resolution instructions",
            "similarity_score": 0.85,
            "rrf_score": 0.03,
        }],
    )

    result = pipeline.analyze_knowledge_base_ticket("Application login failure")
    candidate = result["results"][0]

    assert candidate["guidance_eligible"] is True
    assert candidate["resolution_steps"] == "Approved resolution instructions"

