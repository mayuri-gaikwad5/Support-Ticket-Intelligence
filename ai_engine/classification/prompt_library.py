
CATEGORIES = {
    "Technical Issue": "Software functionality failure, unexpected errors, crashes, failed operations or broken features.",
    "Payment / Billing": "Payment failures, duplicate charges, invoices, refunds or incorrect billing.",
    "Account / Authentication": "Login failures, password problems, locked accounts, authentication or access permissions.",
    "Application Performance": "Slow loading, delays, lag, freezing or slow processing where operations eventually complete.",
    "Data / Reporting Issue": "Missing, incorrect, outdated or inconsistent business data and report contents.",
    "General Inquiry": "Questions about using existing software features or performing available operations.",
    "Feature Request": "Requests for new functionality or improvements to existing software features.",
    "Other": "Organizational support outside the seven categories, including hardware, equipment and administrative requests."
}


def build_classification_prompt(ticket_text: str) -> str:
    category_list = "\n".join(
        f"- {name}: {description}"
        for name, description in CATEGORIES.items()
    )

    return f"""
Classify the support ticket into one or more of the eight categories below.

CATEGORIES:
{category_list}

RULES:
- Identify every distinct issue explicitly described in the ticket.
- Select only categories supported by the ticket.
- Choose one primary category and any relevant secondary categories.
- A slow operation that eventually completes is Application Performance.
- A failed operation, crash or unexpected error is Technical Issue.
- Incorrect, missing or outdated report contents are Data / Reporting Issue.
- How-to questions about existing features are General Inquiry.
- Do not infer issues that are not stated.
- If unrelated to organizational IT or support, mark out_of_scope.
- If the issue cannot be confidently mapped to a category because essential details are missing, return status "review", with all categories null or empty.
- Do not assume that vague phrases such as "not working properly" indicate a Technical Issue.

TICKET:
{ticket_text}

Return valid JSON only, using this structure:
{{
    "status": "classified | out_of_scope | review",
    "primary_category": "one category or null",
    "secondary_categories": [],
    "identified_issues": [
        {{
            "issue": "brief description",
            "category": "one of the eight categories"
        }}
    ],
    "reason": "brief explanation"
}}
""".strip()
