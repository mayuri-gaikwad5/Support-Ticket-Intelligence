
import json
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

from ai_engine.priority.prompt_library import IMPACT_EXTRACTION_PROMPT


load_dotenv()

MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-3.5-flash-lite")

ALLOWED_VALUES = {
    "security": {"Yes", "Suspected", "No", "Unknown"},
    "scope": {
        "Organization-wide",
        "Multiple users",
        "Individual",
        "Unknown",
    },
    "severity": {
        "Total outage",
        "Degraded",
        "Minor",
        "Unknown",
    },
    "business_impact": {
        "Critical",
        "Important",
        "Non-critical",
        "None",
        "Unknown",
    },
    "workaround": {
        "Available",
        "Unavailable",
        "Unknown",
    },
}


def extract_impact_signals(ticket_description: str) -> dict:
    """
    Extract impact signals from a support ticket using Gemini.

    Gemini extracts evidence only. It does not assign priority.
    """

    if not isinstance(ticket_description, str):
        raise ValueError("Ticket description must be a string.")

    ticket_description = ticket_description.strip()

    if len(ticket_description) < 5:
        raise ValueError(
            "Ticket description must contain at least 5 characters."
        )

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    client = genai.Client(api_key=api_key)

    # Replace only the ticket placeholder.
    # This preserves the JSON braces in the prompt.
    prompt = IMPACT_EXTRACTION_PROMPT.replace(
        "{ticket_description}",
        ticket_description,
    )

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
        extracted_data = json.loads(response.text)
    except json.JSONDecodeError as exc:
        raise ValueError("Gemini returned invalid JSON.") from exc

    if not isinstance(extracted_data, dict):
        raise ValueError("Gemini response must be a JSON object.")

    expected_fields = set(ALLOWED_VALUES)

    if set(extracted_data) != expected_fields:
        raise ValueError(
            "Gemini response contains missing or unexpected fields."
        )

    for field, allowed_values in ALLOWED_VALUES.items():
        value = extracted_data[field]

        if not isinstance(value, str) or value not in allowed_values:
            raise ValueError(
                f"Invalid value for '{field}': {value!r}"
            )

    return extracted_data

