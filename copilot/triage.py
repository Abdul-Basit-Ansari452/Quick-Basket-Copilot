"""Structured ticket triage for the QuickBasket staff CLI."""

from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel

from copilot.safety import mask_pii


TicketCategory = Literal[
    "order_status", "refund", "delivery_problem", "product_question", "complaint", "other",
]
TicketPriority = Literal["low", "normal", "high", "urgent"]
TriageLanguage = Literal["english", "urdu", "roman_urdu", "mixed"]


class TicketTriage(BaseModel):
    """Stable triage result constrained to the business-approved values."""

    category: TicketCategory
    priority: TicketPriority
    language: TriageLanguage
    order_id: str | None = None
    summary: str
    needs_human: bool


def apply_priority_rules(triage: TicketTriage, text: str) -> TicketTriage:
    """Return an independent result for deterministic post-model rules."""
    del text
    return triage.model_copy()


def triage_message(text: str, model: BaseChatModel) -> TicketTriage:
    """Classify one message using the supplied model's structured output."""
    structured_model = model.with_structured_output(TicketTriage)
    triage = structured_model.invoke(mask_pii(text))
    return apply_priority_rules(triage, text)
