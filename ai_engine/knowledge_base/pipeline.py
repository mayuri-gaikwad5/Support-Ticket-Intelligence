
import os

from ai_engine.classification.category_classifier import classify_ticket
from ai_engine.classification.gemini_classifier import (
    classify_ticket_with_gemini,
)
from ai_engine.knowledge_base.retriever import retrieve_knowledge_base_issues
from ai_engine.knowledge_base.hybrid_retriever import (
    retrieve_hybrid_knowledge_base_issues,
)
from ai_engine.team_recommendation.team_recommender import recommend_teams


SIMILARITY_THRESHOLD = 0.70
RETRIEVAL_MODES = {"dense", "hybrid"}


def get_retrieval_mode():
    """Read the retrieval mode at runtime; Dense remains the safe default."""
    mode = os.getenv("KNOWLEDGE_RETRIEVAL_MODE", "dense").strip().lower()
    if mode not in RETRIEVAL_MODES:
        raise ValueError("KNOWLEDGE_RETRIEVAL_MODE must be either 'dense' or 'hybrid'.")
    return mode


def combine_classifications(bart, gemini):
    """Compare independent BART and Gemini predictions."""

    classification = {
        **bart,
        "bart": bart,
        "gemini": gemini,
        "comparison": {},
        "review_required": True,
        "classification_status": "review",
        "confirmed_classification": None,
    }

    if gemini["status"] == "unavailable":
        classification["classification_status"] = "validation_unavailable"
        classification["comparison"] = {
            "primary_match": None,
            "reason": "Gemini validation is temporarily unavailable."
        }
        return classification

    bart_out = bart["status"] == "out_of_scope"
    gemini_out = gemini["status"] == "out_of_scope"

    if bart_out and gemini_out:
        classification["classification_status"] = "out_of_scope"
        classification["review_required"] = False
        classification["comparison"] = {
            "primary_match": None,
            "reason": "Both models identified the request as out of scope."
        }
        return classification

    if bart_out != gemini_out:
        classification["classification_status"] = "disagreement"
        classification["comparison"] = {
            "primary_match": False,
            "reason": "The models disagree about whether the request is in scope."
        }
        return classification

    if gemini["status"] == "review":
        classification["comparison"] = {
            "primary_match": None,
            "reason": gemini["reason"]
        }
        return classification

    primary_match = (
        bart["predicted_category"] == gemini["primary_category"]
    )

    classification["comparison"] = {
        "primary_match": primary_match,
        "reason": (
            None if primary_match
            else (
                f"BART predicted {bart['predicted_category']}, "
                f"while Gemini predicted {gemini['primary_category']}."
            )
        )
    }

    if primary_match:
        classification["classification_status"] = "matched"
        classification["review_required"] = False
    else:
        classification["classification_status"] = "disagreement"

    return classification


def analyze_knowledge_base_ticket(description, top_k=5):

    bart = classify_ticket(description)

    try:
        gemini = classify_ticket_with_gemini(description)

    except Exception:
        gemini = {
            "status": "unavailable",
            "primary_category": None,
            "secondary_categories": [],
            "identified_issues": [],
            "reason": "Gemini validation is temporarily unavailable."
        }

    classification = combine_classifications(bart, gemini)

    # Generate provisional team recommendations from Gemini analysis.
    team_recommendation = None
    team_recommendation_status = "unavailable"

    if gemini["status"] == "classified":
        try:
            team_recommendation = recommend_teams(
                primary_category=gemini["primary_category"],
                secondary_categories=gemini["secondary_categories"],
                identified_issues=gemini["identified_issues"],
                ticket_description=description,
            )
            team_recommendation_status = "available"

        except Exception:
            team_recommendation_status = "unavailable"

    if classification["classification_status"] == "out_of_scope":
        return {
            "status": "out_of_scope",
            "message": "Both models identified this request as outside organizational support scope.",
            "classification": classification,
            "results": []
        }

    if not bart["is_in_scope"]:
        return {
            "status": "manual_review",
            "message": "The models disagree about the request scope. Human review is required.",
            "classification": classification,
            "team_recommendation": team_recommendation,
            "team_recommendation_status": team_recommendation_status,
            "results": []
        }

    retrieval_mode = get_retrieval_mode()

    if retrieval_mode == "hybrid":
        results = retrieve_hybrid_knowledge_base_issues(
            description,
            top_k=top_k,
        )
    else:
        results = retrieve_knowledge_base_issues(
            description,
            top_k=top_k,
        )

    if not results:
        return {
            "status": "no_candidates",
            "message": "No knowledge-base candidates were retrieved.",
            "classification": classification,
            "team_recommendation": team_recommendation,
            "team_recommendation_status": team_recommendation_status,
            "retrieval_mode": retrieval_mode,
            "results": []
        }

    if retrieval_mode == "dense":
        top_score = float(results[0]["similarity_score"])
        relevant_results = [
            {**item, "guidance_eligible": True}
            for item in results
            if float(item["similarity_score"]) >= SIMILARITY_THRESHOLD
        ]

        if relevant_results:
            status = "candidate_match"
            message = "Relevant guidance was found. Verify the source and applicability before using it."
        else:
            status = "manual_review"
            message = "No sufficiently relevant resolution guidance was found. Manual investigation is required."

        return {
            "status": status,
            "message": message,
            "classification": classification,
            "team_recommendation": team_recommendation,
            "team_recommendation_status": team_recommendation_status,
            "retrieval_mode": retrieval_mode,
            "top_similarity_score": top_score,
            "similarity_threshold": SIMILARITY_THRESHOLD,
            "results": relevant_results
        }

    # Hybrid ranks candidates with RRF. RRF scores are ranking signals, not
    # cosine similarities, so the Dense threshold is applied only when a
    # candidate has an actual Dense similarity score. BM25-only and below-
    # threshold candidates remain visible for discovery, not resolution advice.
    hybrid_results = []
    for item in results:
        dense_score = item.get("similarity_score")
        guidance_eligible = (
            dense_score is not None
            and float(dense_score) >= SIMILARITY_THRESHOLD
        )
        hybrid_results.append({
            **item,
            "guidance_eligible": guidance_eligible,
            "relevance_status": (
                "dense_threshold_met" if guidance_eligible else "discovery_only"
            ),
        })

    has_relevant_guidance = any(
        item["guidance_eligible"] for item in hybrid_results
    )
    if has_relevant_guidance:
        status = "candidate_match"
        message = (
            "Hybrid matches were found. Only verified candidates meeting the "
            "Dense relevance threshold can display resolution guidance."
        )
    else:
        status = "manual_review"
        message = (
            "Hybrid candidates are available for discovery, but none met the "
            "Dense relevance threshold for resolution guidance. Manual review is required."
        )

    return {
        "status": status,
        "message": message,
        "classification": classification,
        "team_recommendation": team_recommendation,
        "team_recommendation_status": team_recommendation_status,
        "retrieval_mode": retrieval_mode,
        "top_rrf_score": hybrid_results[0].get("rrf_score"),
        "similarity_threshold": SIMILARITY_THRESHOLD,
        "results": hybrid_results
    }
