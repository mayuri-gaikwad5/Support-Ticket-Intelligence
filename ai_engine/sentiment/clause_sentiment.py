"""Production clause-level sentiment aggregation using spaCy and Horizon."""

from __future__ import annotations

import spacy
from spacy.tokens import Doc, Token

from ai_engine.sentiment.models.horizon_sentiment import analyze_sentiment as analyze_horizon_sentiment

SPACY_MODEL = "en_core_web_sm"
SPLITTABLE_DEPENDENCIES = {"conj", "advcl", "parataxis"}
SUBJECT_DEPENDENCIES = {"nsubj", "nsubjpass", "csubj", "csubjpass", "expl"}
_nlp = None


def _load_parser():
    global _nlp
    if _nlp is None:
        try:
            _nlp = spacy.load(SPACY_MODEL)
        except OSError as exc:
            raise RuntimeError(
                f"spaCy model '{SPACY_MODEL}' is not installed. "
                f"Run: python -m spacy download {SPACY_MODEL}"
            ) from exc
        if not _nlp.has_pipe("parser"):
            raise RuntimeError(
                f"spaCy model '{SPACY_MODEL}' does not include a dependency parser."
            )
    return _nlp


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


def _coordination_marker_indices(clause_head: Token, ordered_heads: list[Token]) -> set[int]:
    if clause_head.dep_ != "conj":
        return set()

    preceding_heads = [
        head for head in ordered_heads
        if head.i < clause_head.i and head.head.i == clause_head.head.i
    ]
    previous_head = max(preceding_heads, key=lambda head: head.i, default=None)
    lower_bound = previous_head.i if previous_head is not None else clause_head.head.i

    return {
        token.i for token in clause_head.doc
        if token.dep_ == "cc"
        and token.head.i == clause_head.head.i
        and lower_bound < token.i < clause_head.i
    }


def _tokens_for_clause(clause_head: Token, ordered_heads: list[Token]) -> list[Token]:
    nested_heads = [
        candidate for candidate in ordered_heads
        if _is_descendant_of(candidate, clause_head)
    ]
    excluded_indices = {
        token.i
        for nested_head in nested_heads
        for token in nested_head.subtree
    }

    for nested_head in nested_heads:
        excluded_indices.update(
            _coordination_marker_indices(nested_head, ordered_heads)
        )

    selected_indices = {
        token.i for token in clause_head.subtree
        if token.i not in excluded_indices
        and not token.is_space
        and not token.is_punct
    }
    selected_indices.update(_coordination_marker_indices(clause_head, ordered_heads))
    return [clause_head.doc[index] for index in sorted(selected_indices)]


def _tokens_to_text(tokens: list[Token]) -> str:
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
        doc.text[run[0].idx:run[-1].idx + len(run[-1])]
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
            if clause_text and any(token.is_alpha for token in tokens):
                extracted.append({
                    "sentence": sentence_number,
                    "dependency": head.dep_,
                    "text": clause_text,
                })
    return extracted


def get_sentiment_breakdown(
    clause_labels: list[str],
    fallback_label: str,
) -> list[str]:
    """Return distinct sentiment labels in the order they first appear."""
    labels = []
    seen = set()

    for raw_label in clause_labels:
        label = raw_label.strip().capitalize()
        if label and label not in seen:
            labels.append(label)
            seen.add(label)

    if not labels:
        fallback = fallback_label.strip().capitalize()
        return [fallback] if fallback else []

    return labels


def aggregate_clause_sentiment(clause_labels: list[str], fallback_label: str) -> str:
    labels = get_sentiment_breakdown(clause_labels, fallback_label)
    if not labels:
        return ""
    if len(labels) == 1:
        return labels[0]
    return "Mixed"


def analyze_ticket_sentiment(text: str) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Ticket text cannot be empty.")

    overall = analyze_horizon_sentiment(text)
    clauses = extract_clauses(_load_parser()(text.strip()))
    clause_results = []

    for index, clause in enumerate(clauses, start=1):
        prediction = analyze_horizon_sentiment(clause["text"])
        clause_results.append({
            "clause_number": index,
            "sentence": clause["sentence"],
            "dependency": clause["dependency"],
            "text": clause["text"],
            "sentiment": prediction["sentiment"].strip().capitalize(),
            "score": prediction["score"],
            "model": prediction.get("model"),
        })

    overall_label = overall["sentiment"].strip().capitalize()
    clause_labels = [item["sentiment"] for item in clause_results]
    sentiment_breakdown = get_sentiment_breakdown(
        clause_labels,
        overall_label,
    )
    final_label = aggregate_clause_sentiment(
        clause_labels,
        overall_label,
    )

    return {
        "sentiment": final_label,
        "sentiment_breakdown": sentiment_breakdown,
        "score": overall["score"],
        "overall_sentiment": overall_label,
        "overall_score": overall["score"],
        "is_mixed_sentiment": final_label == "Mixed",
        "clause_sentiments": clause_results,
        "aggregation_method": (
            "Distinct clause sentiment labels are preserved in sentiment_breakdown; "
            "the legacy sentiment field remains Mixed when more than one distinct "
            "label is present. Whole-ticket Horizon prediction is used only when "
            "no clauses are extracted."
        ),
        "model": overall.get("model"),
    }
