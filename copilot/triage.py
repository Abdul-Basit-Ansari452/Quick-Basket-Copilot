"""Structured ticket triage for the QuickBasket staff CLI."""

from typing import Literal

from pydantic import BaseModel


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
