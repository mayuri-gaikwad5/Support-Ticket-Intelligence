"""
Inspect and aggregate mixed sentiment using Horizon and spaCy.

Diagnostic only: production sentiment analysis is not changed and no accuracy
metrics are calculated. spaCy identifies grammatical clauses; Horizon predicts
sentiment for the complete ticket and each extracted clause.

The overall ticket label remains Horizon's prediction for the complete text.
A potential mixed-sentiment candidate is identified only when extracted clauses
include both Positive and Negative predictions. This is a model-generated
candidate, not a human-confirmed result. Review is recommended for mixed
candidates, clause/overall disagreement, or failed clause extraction.

No confidence threshold is applied until it has been calibrated against
human-reviewed data.
"""

from __future__ import annotations

import spacy
from spacy.tokens import Doc, Token

from ai_engine.sentiment.evaluation.inspect_mixed_sentiment import MIXED_TICKETS
from ai_engine.sentiment.models.horizon_sentiment import analyze_sentiment


SPACY_MODEL = "en_core_web_sm"

SPLITTABLE_DEPENDENCIES = {"conj", "advcl", "parataxis"}
SUBJECT_DEPENDENCIES = {
    "nsubj",
    "nsubjpass",
    "csubj",
    "csubjpass",
    "expl",
}
POLARITY_LABELS = {"Positive", "Negative"}


def load_parser():
    try:
        nlp = spacy.load(SPACY_MODEL)
    except OSError as exc:
        raise RuntimeError(
            f"spaCy model '{SPACY_MODEL}' is not installed. Run: "
            f"python -m spacy download {SPACY_MODEL}"
        ) from exc

    if not nlp.has_pipe("parser"):
        raise RuntimeError(
            f"spaCy model '{SPACY_MODEL}' does not include a dependency parser."
        )
    return nlp


def _has_own_subject(clause_head: Token) -> bool:
    return any(child.dep_ in SUBJECT_DEPENDENCIES for child in clause_head.children)


def _is_independent_clause_candidate(token: Token) -> bool:
    return (
        token.dep_ in SPLITTABLE_DEPENDENCIES
        and token.pos_ in {"VERB", "AUX"}
        and _has_own_subject(token)
    )


def _is_descendant_of(token: Token, ancestor: Token) -> bool:
    return token.i != ancestor.i and ancestor in token.ancestors


def _coordination_marker_indices(
    clause_head: Token,
    ordered_heads: list[Token],
) -> set[int]:
    """Assign parser-identified coordinating markers to their conjunct clause."""
    if clause_head.dep_ != "conj":
        return set()

    preceding_heads = [
        head for head in ordered_heads
        if head.i < clause_head.i and head.head.i == clause_head.head.i
    ]
    previous_head = max(preceding_heads, key=lambda head: head.i, default=None)
    lower_bound = previous_head.i if previous_head is not None else clause_head.head.i

    return {
        token.i
        for token in clause_head.doc
        if token.dep_ == "cc"
        and token.head.i == clause_head.head.i
        and lower_bound < token.i < clause_head.i
    }


def _tokens_for_clause(
    clause_head: Token,
    ordered_heads: list[Token],
) -> list[Token]:
    nested_heads = [
        candidate for candidate in ordered_heads
        if _is_descendant_of(candidate, clause_head)
    ]

    excluded_indices = {
        token.i
        for nested_head in nested_heads
        for token in nested_head.subtree
    }

    markers_for_children = set()
    for nested_head in nested_heads:
        markers_for_children.update(
            _coordination_marker_indices(nested_head, ordered_heads)
        )
    excluded_indices.update(markers_for_children)

    selected_indices = {
        token.i for token in clause_head.subtree
        if token.i not in excluded_indices
        and not token.is_space
        and not token.is_punct
    }
    selected_indices.update(_coordination_marker_indices(clause_head, ordered_heads))

    return [clause_head.doc[index] for index in sorted(selected_indices)]


def _tokens_to_text(tokens: list[Token]) -> str:
    """Rebuild selected source spans without concatenating separated words."""
    if not tokens:
        return ""

    runs: list[list[Token]] = []
    for token in tokens:
        if not runs or token.i != runs[-1][-1].i + 1:
            runs.append([token])
        else:
            runs[-1].append(token)

    doc = tokens[0].doc
    segments = [
        doc.text[run[0].idx : run[-1].idx + len(run[-1])]
        for run in runs
    ]
    return " ".join(segment.strip() for segment in segments if segment.strip())


def extract_clauses(doc: Doc) -> list[dict]:
    extracted = []

    for sentence_number, sentence in enumerate(doc.sents, start=1):
        root = sentence.root
        clause_heads = [root]
        clause_heads.extend(
            token for token in sentence
            if token.i != root.i and _is_independent_clause_candidate(token)
        )
        ordered_heads = sorted(
            {head.i: head for head in clause_heads}.values(),
            key=lambda token: token.i,
        )

        for head in ordered_heads:
            tokens = _tokens_for_clause(head, ordered_heads)
            clause_text = _tokens_to_text(tokens)
            if not clause_text or not any(token.is_alpha for token in tokens):
                continue

            extracted.append(
                {
                    "sentence": sentence_number,
                    "dependency": head.dep_,
                    "text": clause_text,
                }
            )

    return extracted


def _normalize_label(value: str) -> str:
    return value.strip().capitalize()


def aggregate_ticket_sentiment(ticket_text: str, clauses: list[dict]) -> dict:
    """Keep the whole-ticket prediction and expose clause-level evidence."""
    overall_result = analyze_sentiment(ticket_text)
    clause_results = []

    for index, clause in enumerate(clauses, start=1):
        prediction = analyze_sentiment(clause["text"])
        clause_results.append(
            {
                "clause_number": index,
                "sentence": clause["sentence"],
                "dependency": clause["dependency"],
                "text": clause["text"],
                "sentiment": _normalize_label(prediction["sentiment"]),
                "score": prediction["score"],
                "model": prediction.get("model"),
            }
        )

    overall_label = _normalize_label(overall_result["sentiment"])
    clause_labels = {item["sentiment"] for item in clause_results}
    has_positive = "Positive" in clause_labels
    has_negative = "Negative" in clause_labels
    mixed_candidate = has_positive and has_negative

    review_reasons = []
    if mixed_candidate:
        review_reasons.append("potential_mixed_sentiment_requires_confirmation")

    differing_clauses = [
        item for item in clause_results
        if item["sentiment"] != overall_label
    ]
    if differing_clauses:
        review_reasons.append("clause_predictions_differ_from_overall_prediction")

    if not clause_results:
        review_reasons.append("no_clauses_extracted")

    return {
        "overall_sentiment": overall_label,
        "overall_score": overall_result["score"],
        "model": overall_result.get("model"),
        "potential_mixed_sentiment": mixed_candidate,
        "mixed_sentiment_status": "pending_human_review" if mixed_candidate else "not_detected",
        "needs_human_review": bool(review_reasons),
        "review_reasons": review_reasons,
        "clause_sentiments": clause_results,
        "confidence_threshold_applied": False,
        "confidence_threshold_note": (
            "No threshold is applied; confidence thresholds require calibration "
            "against human-reviewed IT tickets."
        ),
    }


def main() -> None:
    nlp = load_parser()
    print("HORIZON + SPACY MIXED-SENTIMENT AGGREGATION INSPECTION")
    print("Diagnostic only: production code and accuracy metrics are unchanged.")
    print(f"spaCy model: {SPACY_MODEL}")
    print("Sentiment model: Horizon only")
    print("=" * 96)

    for ticket in MIXED_TICKETS:
        clauses = extract_clauses(nlp(ticket["text"]))
        result = aggregate_ticket_sentiment(ticket["text"], clauses)

        print(f"\nTicket {ticket['id']}: {ticket['text']}")
        print(
            f"Overall: {result['overall_sentiment']} "
            f"(score={result['overall_score']:.4f})"
        )
        print(f"Potential mixed-sentiment candidate: {result['potential_mixed_sentiment']}")
        print(f"Mixed-sentiment status: {result['mixed_sentiment_status']}")
        print(f"Needs human review: {result['needs_human_review']}")
        print(f"Review reasons: {result['review_reasons'] or 'None'}")
        print("Clause predictions:")
        for clause in result["clause_sentiments"]:
            print(
                f"  {clause['clause_number']}. {clause['text']} -> "
                f"{clause['sentiment']} (score={clause['score']:.4f})"
            )
        print(
            "Confidence threshold: not applied "
            "(requires human-reviewed calibration data)"
        )
        print("-" * 96)


if __name__ == "__main__":
    main()
