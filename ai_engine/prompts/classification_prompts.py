from ai_engine.classification.category_store import get_categories


def build_classification_prompt(ticket_text: str, categories=None) -> str:
    """Build the existing classification prompt with live categories."""
    categories = get_categories() if categories is None else categories
    category_list = "\n".join(
        f"- {name}: {description}"
        for name, description in categories.items()
    )

    category_names = ", ".join(categories)

    return f'''
Classify the support ticket into one or more of the currently configured categories below.

CATEGORIES:
{category_list}

RULES:
- Identify every distinct issue explicitly described in the ticket.
- Select only categories supported by the ticket.
- Choose one primary category and any relevant secondary categories.
- A slow operation that eventually completes should be assigned to the category whose description best matches the performance issue.
- A failed operation, crash or unexpected error should be assigned to the category whose description best matches the malfunction.
- Do not infer issues that are not stated.
- If unrelated to organizational IT or support, mark out_of_scope.
- If the issue cannot be confidently mapped to a category because essential details are missing, return status "review", with all categories null or empty.
- Do not assume that vague phrases such as "not working properly" identify a particular category.
- Every category value must exactly match one of these configured names: {category_names}.
- Do not invent, rename, or return categories that are not listed above.

TICKET:
{ticket_text}

Return valid JSON only, using this structure:
{{
    "status": "classified | out_of_scope | review",
    "primary_category": "one configured category or null",
    "secondary_categories": [],
    "identified_issues": [
        {{
            "issue": "brief description",
            "category": "one configured category"
        }}
    ],
    "reason": "brief explanation"
}}
'''.strip()
