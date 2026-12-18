
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types


load_dotenv()

MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-3.5-flash-lite")


def summarize_ticket(
    ticket_description,
    primary_category=None,
    secondary_categories=None,
    identified_issues=None,
):
    """Generate a concise, evidence-based support ticket summary."""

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

    prompt = f"""
You are an experienced IT support ticket analyst.

Generate a concise and accurate summary of the support ticket.

ORIGINAL TICKET:
{ticket_description}

SUPPORTING CONTEXT:
Primary category: {primary_category or "Not confirmed"}
Secondary categories: {secondary_categories}
Identified issues: {identified_issues}

INSTRUCTIONS:

1. Summarize the main problem in 2–3 sentences.
2. Preserve important technical details and reported symptoms.
3. Include the user or business impact only when explicitly stated.
4. Use the confirmed category as supporting context, not as a replacement
   for the original ticket.
5. Do not invent root causes, technical details, severity, or impact.
6. Do not treat assumptions or AI predictions as established facts.
7. If supporting context conflicts with the original ticket,
   prioritize the original ticket.
8. Use clear, professional language.
9. Return only the summary, without headings or introductory phrases.
"""

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0,
        ),
    )

    if not response.text or not response.text.strip():
        raise RuntimeError("Gemini returned an empty ticket summary.")

    return {
        "summary": response.text.strip(),
        "model": MODEL_NAME,
    }
