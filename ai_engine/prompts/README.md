# Centralized LLM Prompt Library

This package contains the prompt templates used by SupportIQ's production
Gemini workflows. It centralizes prompt text without centralizing model
execution.

## Prompt inventory

| Module | Feature | Builder / constant |
| --- | --- | --- |
| `classification_prompts.py` | Dynamic ticket classification | `build_classification_prompt` |
| `priority_prompts.py` | Priority impact-signal extraction | `IMPACT_EXTRACTION_PROMPT` |
| `team_recommendation_prompts.py` | Support team recommendation | `build_team_recommendation_prompt` |
| `summarization_prompts.py` | Ticket summarization | `build_ticket_summary_prompt` |

## Execution boundary

Feature modules remain responsible for Gemini client creation, model selection,
generation configuration, retries, response parsing, schema/value validation,
and feature-specific error handling. This package only constructs prompt text.

Classification continues to load category names and descriptions dynamically
from the category store. Priority extraction continues to substitute only the
`{ticket_description}` placeholder so the JSON example braces remain intact.

The existing feature-local prompt-library modules remain as compatibility
wrappers for callers that import their previous paths.

## Change policy

Prompt wording and expected response structures are preserved from the
pre-centralization implementation. Prompt content changes should be reviewed
and tested separately from prompt-library refactors.
