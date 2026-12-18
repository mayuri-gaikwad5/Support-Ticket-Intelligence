
from functools import lru_cache
from transformers import pipeline


MODEL_NAME = "facebook/bart-large-mnli"


# Load the model only once.
@lru_cache(maxsize=1)
def load_classifier():
    return pipeline(
        "zero-shot-classification",
        model=MODEL_NAME,
        device=-1
    )


SCOPE_LABELS = [
    "A support request related to organizational software, IT systems, user accounts, billing, application performance, or business data",

    "A request unrelated to organizational software or IT support, such as personal travel planning, food, entertainment, or general life advice"
]


CATEGORY_DESCRIPTIONS = {
    "Technical Issue":
        "a software malfunction involving application crashes, unexpected system errors, failed file uploads, broken operations, or software functionality not working as intended, excluding slow response and login problems",

    "Payment / Billing":
        "a problem involving subscription payments, duplicate charges, invoices, refunds, payment failures, or incorrect billing amounts",

    "Account / Authentication":
        "a problem involving user account access, login failures, incorrect credentials, locked accounts, password resets, authentication failures, or user permissions",

    "Application Performance":
        "a problem involving slow application response, long loading times, system latency, freezing, timeouts, or application availability under workload",

    "Feature Request":
        "a request to introduce new software functionality, add capabilities, improve existing features, or enhance the product",

    "Data / Reporting Issue":
        "a problem involving incorrect, missing, inconsistent, incomplete, or inaccessible business data, reports, or analytics",

    
    "General Inquiry":
        "a question asking how to use an existing software feature, perform an operation in the application, navigate its interface, or understand available software functionality, without reporting a malfunction or requesting a new feature",

    
    
    
    "Other":
    "an organizational support request that falls outside the defined software-related categories, including non-software operational, physical equipment, hardware, and administrative support"




}


def classify_ticket(ticket_text):

    if not ticket_text or not ticket_text.strip():
        raise ValueError("Ticket text cannot be empty.")

    classifier = load_classifier()

    # Step 1: Scope detection
    scope_result = classifier(
        ticket_text,
        candidate_labels=SCOPE_LABELS,
        hypothesis_template="This text is {}."
    )

    is_in_scope = scope_result["labels"][0] == SCOPE_LABELS[0]

    scope_scores = dict(
        zip(scope_result["labels"], scope_result["scores"])
    )

    # Step 2: Skip category classification if out of scope
    if not is_in_scope:
        return {
            "status": "out_of_scope",
            "is_in_scope": False,
            "predicted_category": None,
            "category_score": None,
            "category_scores": {},
            "scope_scores": scope_scores
        }

    # Step 3: Category classification
    descriptions = list(CATEGORY_DESCRIPTIONS.values())

    category_result = classifier(
        ticket_text,
        candidate_labels=descriptions,
        hypothesis_template="The primary subject of this support ticket is {}."
    )

    # Map model descriptions back to category names
    description_to_category = {
        description: category
        for category, description in CATEGORY_DESCRIPTIONS.items()
    }

    category_scores = {
        description_to_category[label]: score
        for label, score in zip(
            category_result["labels"],
            category_result["scores"]
        )
    }

    predicted_category = description_to_category[
        category_result["labels"][0]
    ]

    return {
        "status": "classified",
        "is_in_scope": True,
        "predicted_category": predicted_category,
        "category_score": category_result["scores"][0],
        "category_scores": category_scores,
        "scope_scores": scope_scores
    }
