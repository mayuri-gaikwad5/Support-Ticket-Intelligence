
import json
import logging
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types, errors


load_dotenv()

MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-3.5-flash-lite")

MAX_GENERATION_ATTEMPTS = 2
RETRY_DELAY_SECONDS = 3

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


TEAM_RESPONSIBILITIES = {
    "Backend Development": (
        "Server-side application logic, API processing, "
        "business logic, and backend services."
    ),
    "Frontend Development": (
        "User interface components, browser-side behavior, "
        "UI rendering, and client-side performance."
    ),
    "Infrastructure / DevOps": (
        "Server health, deployment, hosting, networking, "
        "infrastructure configuration, and service availability."
    ),
    "Database Team": (
        "Database connectivity, query performance, "
        "data access, and database operations."
    ),
    "Finance / Billing Support": (
        "Payment processing, invoices, refunds, "
        "billing discrepancies, and financial transactions."
    ),
    "Customer Support": (
        "User guidance, account assistance, general support, "
        "and issues requiring customer communication."
    ),
    "Product / Business Team": (
        "Business requirements, product behavior, "
        "feature decisions, and process-related concerns."
    ),
}

ALLOWED_TEAMS = set(TEAM_RESPONSIBILITIES)


def recommend_teams(
    primary_category,
    secondary_categories=None,
    identified_issues=None,
    ticket_description=None,
):
    """Generate explainable support team recommendations using Gemini."""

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

    context = {
        "ticket_description": ticket_description,
        "primary_category": primary_category,
        "secondary_categories": secondary_categories,
        "identified_issues": identified_issues,
        "available_teams": sorted(ALLOWED_TEAMS),
        "team_responsibilities": TEAM_RESPONSIBILITIES,
    }

    prompt = f"""
You are an experienced IT support routing assistant.

Your task is to recommend the most appropriate support teams
for the given support ticket.

TICKET INFORMATION:
{json.dumps(context, indent=2)}

INSTRUCTIONS:

1. Analyze both the ticket description and its categories.
2. Consider the actual issue and technical or business area involved.
3. Recommend teams only from the provided available teams.
4. Select one primary team when sufficient evidence exists.
5. Recommend additional teams only when they have a meaningful
   responsibility in resolving a distinct or related part of the issue.
6. Do not recommend teams merely because they are associated
   with a category.
7. Do not invent technical causes or assume responsibilities
   unsupported by the ticket.
8. For multiple issues, evaluate the responsible teams for
   each issue and avoid duplicate team recommendations.
9. Explain why each team is recommended using evidence from
   the ticket.
10. If the available information is insufficient, return
    a null primary_team and an empty recommended_teams list.
11. Do not determine or modify ticket priority.
12. Use the provided team responsibilities when selecting teams.
13. Do not assign Frontend Development merely because the issue
    involves a dashboard or user interface.
14. For performance issues, distinguish between client-side,
    server-side, infrastructure, and database-related evidence.
15. Do not assume a root cause when the ticket does not provide
    enough evidence.
16. If the responsible technical layer is unclear, recommend
    only the team best supported by the available evidence.
17. When the ticket describes a general application performance
    issue without identifying the technical layer, prefer a team
    supported by the described symptoms rather than guessing
    the root cause.

Return valid JSON only, using this structure:

{{
    "primary_team": "team name or null",
    "recommended_teams": [
        {{
            "team": "team name",
            "role": "Primary or Additional",
            "related_issue": "issue handled by this team",
            "reason": "explanation for recommending this team",
            "evidence": "supporting information from the ticket"
        }}
    ]
}}
"""

    response = None

    for attempt in range(1, MAX_GENERATION_ATTEMPTS + 1):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0,
                ),
            )
            break

        except errors.APIError as exc:
            status_code = getattr(exc, "code", None)

            if (
                status_code not in RETRYABLE_STATUS_CODES
                or attempt == MAX_GENERATION_ATTEMPTS
            ):
                raise

            logging.warning(
                "Gemini team recommendation failed with HTTP %s. "
                "Retrying attempt %s/%s after %s seconds.",
                status_code,
                attempt + 1,
                MAX_GENERATION_ATTEMPTS,
                RETRY_DELAY_SECONDS,
            )

            time.sleep(RETRY_DELAY_SECONDS)

    if response is None or not response.text:
        raise RuntimeError("Gemini returned an empty recommendation.")

    try:
        result = json.loads(response.text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "Gemini returned invalid recommendation JSON."
        ) from exc

    if not isinstance(result, dict):
        raise ValueError("Invalid recommendation response.")

    if set(result) != {"primary_team", "recommended_teams"}:
        raise ValueError("Invalid recommendation response structure.")

    recommendations = result["recommended_teams"]
    primary_team = result["primary_team"]

    if not isinstance(recommendations, list):
        raise ValueError("Recommended teams must be a list.")

    seen_teams = set()
    primary_count = 0

    for item in recommendations:
        required_fields = {
            "team",
            "role",
            "related_issue",
            "reason",
            "evidence",
        }

        if not isinstance(item, dict) or set(item) != required_fields:
            raise ValueError("Invalid team recommendation structure.")

        if item["team"] not in ALLOWED_TEAMS:
            raise ValueError("Gemini recommended an unsupported team.")

        if item["team"] in seen_teams:
            raise ValueError("Duplicate team recommendation.")

        if item["role"] not in {"Primary", "Additional"}:
            raise ValueError("Invalid recommendation role.")

        if any(
            not isinstance(item[field], str) or not item[field].strip()
            for field in required_fields - {"team", "role"}
        ):
            raise ValueError("Recommendation details cannot be empty.")

        if item["role"] == "Primary":
            primary_count += 1

        seen_teams.add(item["team"])

    if primary_team is not None and primary_team not in ALLOWED_TEAMS:
        raise ValueError("Invalid primary team.")

    if primary_team is None:
        if recommendations or primary_count:
            raise ValueError("Inconsistent empty recommendation response.")
    else:
        if primary_count != 1:
            raise ValueError("Exactly one primary team is required.")

        if primary_team not in seen_teams:
            raise ValueError("Primary team is missing from recommendations.")

        if not any(
            item["team"] == primary_team and item["role"] == "Primary"
            for item in recommendations
        ):
            raise ValueError("Primary team and role do not match.")

    return result
