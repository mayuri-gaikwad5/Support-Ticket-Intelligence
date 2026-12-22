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

    prompt = f"""
You are an IT support ticket summarizer. Produce a faithful, concise
summary of the ORIGINAL TICKET.

<original_ticket>
{ticket_description.strip()}
</original_ticket>

The following fields are auxiliary classification context only. They may
be model-generated, incomplete, or incorrect. They are NOT evidence and
must never add facts to the summary:
- Primary category: {primary_category or "Not confirmed"}
- Secondary categories: {secondary_categories}
- Identified issues: {identified_issues}

SUMMARY REQUIREMENTS:

Write 2–3 concise sentences. Consider these four aspects, but include
only information explicitly stated in the original ticket:

1. Primary issue: what the user reports is wrong.
2. Affected functionality or service: the named application, feature,
   component, or service, if provided.
3. Reported impact: the effect on the user or business, if described.
4. Resolution-relevant details: supplied symptoms, error messages,
   actions already tried, timing, or other technical context.

GROUNDING RULES (MANDATORY):

- Treat the original ticket as the sole factual source.
- Do not infer or invent a root cause, diagnosis, severity, urgency,
  business impact, affected users, technical detail, or attempted fix.
- Do not convert a category or identified issue from auxiliary context
  into a factual statement unless the original ticket independently says it.
- Preserve the user's meaning, uncertainty, and important technical wording.
  Do not exaggerate or make the issue sound more certain or severe.
- If an aspect is not mentioned, omit it. Do not guess and do not fill gaps
  with generic assumptions.
- Do not add recommendations, troubleshooting steps, or a proposed solution.
- If the original ticket is unclear, preserve that uncertainty rather than
  resolving it through assumptions.

Return only the summary. Do not add headings, labels, or introductory text.
"""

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
