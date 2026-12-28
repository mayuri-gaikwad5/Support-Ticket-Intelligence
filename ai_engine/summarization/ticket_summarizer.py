import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

from ai_engine.prompts.summarization_prompts import build_ticket_summary_prompt


load_dotenv()

MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-3.5-flash-lite")


def summarize_ticket(
    ticket_description,
    primary_category=None,
    secondary_categories=None,
    identified_issues=None,
):
    """Generate a concise summary grounded in the original ticket."""

    if (
        not isinstance(ticket_description, str)
        or not ticket_description.strip()
    ):
        raise ValueError("Ticket description is required.")

    secondary_categories = secondary_categories or []
    identified_issues = identified_issues or []

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    client = genai.Client(api_key=api_key)

    prompt = build_ticket_summary_prompt(
        ticket_description=ticket_description,
        primary_category=primary_category,
        secondary_categories=secondary_categories,
        identified_issues=identified_issues,
    )

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0,
        ),
    )

    summary = response.text.strip() if response.text else ""
    if not summary:
        raise RuntimeError("Gemini returned an empty ticket summary.")

    return {
        "summary": summary,
        "model": MODEL_NAME,
    }
