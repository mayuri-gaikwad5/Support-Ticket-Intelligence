import json
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

from ai_engine.classification.category_store import get_categories
from ai_engine.classification.prompt_library import build_classification_prompt

load_dotenv()

MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-3.5-flash-lite")

ALLOWED_STATUSES = {"classified", "out_of_scope", "review"}


def classify_ticket_with_gemini(ticket_description: str) -> dict:
    """Identify all relevant support ticket categories using Gemini."""

    if not isinstance(ticket_description, str):
        raise ValueError("Ticket description must be a string.")

    ticket_description = ticket_description.strip()
    if len(ticket_description) < 5:
        raise ValueError("Ticket description must contain at least 5 characters.")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    categories = get_categories()
    allowed_categories = set(categories)

    client = genai.Client(api_key=api_key)
    prompt = build_classification_prompt(ticket_description)

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0,
        ),
    )

    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")

    try:
        result = json.loads(response.text)
    except json.JSONDecodeError as exc:
        raise ValueError("Gemini returned invalid JSON.") from exc

    required_fields = {
        "status",
        "primary_category",
        "secondary_categories",
        "identified_issues",
        "reason",
    }
    if not isinstance(result, dict) or set(result) != required_fields:
        raise ValueError("Gemini returned an invalid response structure.")

    if result["status"] not in ALLOWED_STATUSES:
        raise ValueError("Gemini returned an invalid classification status.")

    primary = result["primary_category"]
    secondary = result["secondary_categories"]
    issues = result["identified_issues"]

    if not isinstance(secondary, list) or not isinstance(issues, list):
        raise ValueError("Categories and identified issues must be lists.")

    if primary is not None and primary not in allowed_categories:
        raise ValueError("Gemini returned an invalid primary category.")

    if any(category not in allowed_categories for category in secondary):
        raise ValueError("Gemini returned an invalid secondary category.")

    if len(secondary) != len(set(secondary)):
        raise ValueError("Duplicate secondary categories returned.")

    if primary in secondary:
        raise ValueError("Primary category cannot also be secondary.")

    if result["status"] == "classified" and primary is None:
        raise ValueError("A classified ticket must have a primary category.")

    if result["status"] == "out_of_scope" and (primary is not None or secondary):
        raise ValueError("Out-of-scope tickets cannot have categories.")

    for issue in issues:
        if not isinstance(issue, dict):
            raise ValueError("Each identified issue must be an object.")
        if set(issue) != {"issue", "category"}:
            raise ValueError("Invalid identified issue structure.")
        if (
            not isinstance(issue["issue"], str)
            or not issue["issue"].strip()
            or issue["category"] not in allowed_categories
        ):
            raise ValueError("Invalid identified issue.")

    if not isinstance(result["reason"], str):
        raise ValueError("Classification reason must be a string.")

    return result
