"""Backward-compatible import for the centralized classification prompt."""

from ai_engine.classification.category_store import get_categories
from ai_engine.prompts.classification_prompts import (
    build_classification_prompt as _build_classification_prompt,
)


def build_classification_prompt(ticket_text: str) -> str:
    """Preserve the existing prompt-library API and dynamic category lookup."""
    return _build_classification_prompt(
        ticket_text,
        categories=get_categories(),
    )
