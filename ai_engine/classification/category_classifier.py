from functools import lru_cache

from transformers import pipeline

from ai_engine.classification.category_store import get_categories


MODEL_NAME = "facebook/bart-large-mnli"

SCOPE_LABELS = [
    "A support request related to organizational software, IT systems, user accounts, billing, application performance, or business data",
    "A request unrelated to organizational software or IT support, such as personal travel planning, food, entertainment, or general life advice",
]


@lru_cache(maxsize=1)
def load_classifier():
    return pipeline(
        "zero-shot-classification",
        model=MODEL_NAME,
        device=-1,
    )


def classify_ticket(ticket_text):
    if not isinstance(ticket_text, str) or not ticket_text.strip():
        raise ValueError("Ticket text cannot be empty.")

    categories = get_categories()
    classifier = load_classifier()

    scope_result = classifier(
        ticket_text,
        candidate_labels=SCOPE_LABELS,
        hypothesis_template="This text is {}.",
    )

    is_in_scope = scope_result["labels"][0] == SCOPE_LABELS[0]
    scope_scores = dict(zip(scope_result["labels"], scope_result["scores"]))

    if not is_in_scope:
        return {
            "status": "out_of_scope",
            "is_in_scope": False,
            "predicted_category": None,
            "category_score": None,
            "category_scores": {},
            "scope_scores": scope_scores,
        }

    description_to_category = {
        description: name
        for name, description in categories.items()
    }
    descriptions = list(description_to_category)

    category_result = classifier(
        ticket_text,
        candidate_labels=descriptions,
        hypothesis_template="The primary subject of this support ticket is {}.",
    )

    category_scores = {
        description_to_category[label]: score
        for label, score in zip(
            category_result["labels"],
            category_result["scores"],
        )
    }
    predicted_category = description_to_category[category_result["labels"][0]]

    return {
        "status": "classified",
        "is_in_scope": True,
        "predicted_category": predicted_category,
        "category_score": category_result["scores"][0],
        "category_scores": category_scores,
        "scope_scores": scope_scores,
    }
