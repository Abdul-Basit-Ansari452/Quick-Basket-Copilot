"""Structured ticket triage for the QuickBasket staff CLI."""

import re
from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel

from copilot.safety import mask_pii
from copilot.store import normalize_order_id


TicketCategory = Literal[
    "order_status", "refund", "delivery_problem", "product_question", "complaint", "other",
]
TicketPriority = Literal["low", "normal", "high", "urgent"]
TriageLanguage = Literal["english", "urdu", "roman_urdu", "mixed"]

SAFETY_TERMS = (
    "fire", "smoke", "spark", "sparks", "shock", "burn", "burnt", "poison",
    "poisoning", "vomit", "vomiting", "sick", "hospital", "aag", "dhuan",
    "dhuaan", "bimar", "bimaar", "ulti",
)


class TicketTriage(BaseModel):
    """Stable triage result constrained to the business-approved values."""

    category: TicketCategory
    priority: TicketPriority
    language: TriageLanguage
    order_id: str | None = None
    summary: str
    needs_human: bool


def apply_priority_rules(triage: TicketTriage, text: str) -> TicketTriage:
    """Apply deterministic order-ID and priority rules to a model result."""
    match = re.search(r"(?<![A-Za-z0-9])#?QB[- ]?(\d{4})(?!\d)", text, re.IGNORECASE)
    if match:
        order_id = normalize_order_id(match.group(0))
    elif triage.order_id is not None and re.fullmatch(r"QB-\d{4}", triage.order_id):
        order_id = triage.order_id
    else:
        order_id = None
    updates: dict[str, str | bool | None] = {"order_id": order_id}
    safety_pattern = r"(?<!\w)(?:" + "|".join(re.escape(term) for term in SAFETY_TERMS) + r")(?!\w)"
    if re.search(safety_pattern, text, flags=re.IGNORECASE):
        updates.update(priority="urgent", needs_human=True)
    return triage.model_copy(update=updates)


def triage_message(text: str, model: BaseChatModel) -> TicketTriage:
    """Classify one message using the supplied model's structured output."""
    structured_model = model.with_structured_output(TicketTriage)
    triage = structured_model.invoke(mask_pii(text))
    return apply_priority_rules(triage, text)
