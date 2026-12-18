
from transformers import pipeline

# Load the zero-shot classification model
classifier = pipeline(
    "zero-shot-classification",
    model="facebook/bart-large-mnli",
    device=-1  # CPU
)

# Sample support ticket
ticket = """
I am unable to log in to my company account.
The system keeps showing invalid credentials
even though my password is correct.
"""

categories = [
    "Technical Issue: a software or system malfunction, error, crash, or technical feature not working as intended",

    "Payment / Billing: a problem or question related to payments, invoices, refunds, subscriptions, or billing charges",

    "Account / Authentication: a problem related to login, passwords, authentication, account access, or user permissions",

    "Application Performance: an application running slowly, responding late, freezing, or experiencing availability problems",

    "Feature Request: a request for a new feature, functionality, improvement, or enhancement to an existing product",

    "Data / Reporting Issue: incorrect, missing, inconsistent, or inaccessible data, reports, or analytics",

    "General Inquiry: a question seeking information, guidance, or clarification about an existing product, service, or support process",

    "Other: a request, complaint, or issue unrelated to the technical, billing, account, performance, feature, or data support categories"
]

# Perform classification
result = classifier(
    ticket,
    candidate_labels=categories,
    hypothesis_template="The primary subject of this support ticket is {}."
)

print("\n========== CLASSIFICATION RESULT ==========")
print("Predicted category:", result["labels"][0])
print("Top score:", round(result["scores"][0], 4))

print("\nAll category scores:")
for label, score in zip(result["labels"], result["scores"]):
    print(f"{label}: {score:.4f}")
scope_labels = [
    "A support request related to organizational software, IT systems, user accounts, billing, application performance, or business data",

    "A request unrelated to organizational software or IT support, such as personal travel planning, food, entertainment, or general life advice"
]

scope_result = classifier(
    ticket,
    candidate_labels=scope_labels,
    hypothesis_template="This text is {}."
)

print("\n========== SCOPE DETECTION ==========")
print("Predicted scope:", scope_result["labels"][0])
print("Top score:", round(scope_result["scores"][0], 4))

for label, score in zip(scope_result["labels"], scope_result["scores"]):
    print(f"{label}: {score:.4f}")