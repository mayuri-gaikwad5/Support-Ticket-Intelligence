"""
Inspect mixed sentiment using spaCy's pretrained dependency parser.

Diagnostic only: this does not alter production sentiment analysis or
calculate accuracy. Sentence boundaries and clause boundaries are derived
from spaCy's pretrained dependency parser; no conjunction word list is used.

Run:
    python -m ai_engine.sentiment.evaluation.inspect_spacy_clause_sentiment
"""

from __future__ import annotations

import spacy
from spacy.tokens import Doc, Token

from ai_engine.sentiment.evaluation.inspect_mixed_sentiment import MIXED_TICKETS
from ai_engine.sentiment.evaluation.cardiff_sentiment import (
    analyze_sentiment as analyze_cardiff,
)
from ai_engine.sentiment.models.horizon_sentiment import (
    analyze_sentiment as analyze_horizon,
)


SPACY_MODEL = "en_core_web_sm"

SPLITTABLE_DEPENDENCIES = {"conj", "advcl", "parataxis"}
SUBJECT_DEPENDENCIES = {
    "nsubj",
    "nsubjpass",
    "csubj",
    "csubjpass",
    "expl",
}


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

    # Coordinating markers are reassigned by dependency attachment and token
    # order, not by inspecting their spelling.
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


def print_model_results(model_name: str, analyzer, clauses: list[dict]) -> None:
    print(f"  {model_name}")
    for index, clause in enumerate(clauses, start=1):
        result = analyzer(clause["text"])
        print(
            f"    Clause {index} "
            f"(sentence={clause['sentence']}, dep={clause['dependency']}): "
            f"{clause['text']}\n"
            f"      Prediction: {result['sentiment']} "
            f"(score={result['score']:.4f})"
        )


def main() -> None:
    nlp = load_parser()
    print("SPACY DEPENDENCY-BASED MIXED-SENTIMENT INSPECTION")
    print("Diagnostic only: no ground-truth metrics are calculated.")
    print(f"spaCy model: {SPACY_MODEL}")
    print("=" * 96)

    for ticket in MIXED_TICKETS:
        doc = nlp(ticket["text"])
        clauses = extract_clauses(doc)
        print(f"\nTicket {ticket['id']}: {ticket['text']}")
        print(f"Extracted clauses: {len(clauses)}")

        for index, clause in enumerate(clauses, start=1):
            print(
                f"  Extracted {index} "
                f"(sentence={clause['sentence']}, dep={clause['dependency']}): "
                f"{clause['text']}"
            )

        print_model_results("Horizon Labs", analyze_horizon, clauses)
        print_model_results("CardiffNLP", analyze_cardiff, clauses)
        print("-" * 96)


if __name__ == "__main__":
    main()
