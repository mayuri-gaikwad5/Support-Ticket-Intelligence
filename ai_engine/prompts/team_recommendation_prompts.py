import json


def build_team_recommendation_prompt(context: dict) -> str:
    """Build the existing team-recommendation prompt without altering it."""
    return f"""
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
    \"primary_team\": \"team name or null\",
    \"recommended_teams\": [
        {{
            \"team\": \"team name\",
            \"role\": \"Primary or Additional\",
            \"related_issue\": \"issue handled by this team\",
            \"reason\": \"explanation for recommending this team\",
            \"evidence\": \"supporting information from the ticket\"
        }}
    ]
}}
\"\"\"
