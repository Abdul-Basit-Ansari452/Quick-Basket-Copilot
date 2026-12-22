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
LEGAL_PUBLIC_TERMS = (
    "lawyer", "wakeel", "court", "police", "legal", "viral", "social media",
    "facebook", "tiktok",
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
    summary = " ".join(triage.summary.split())[:120]
    updates: dict[str, str | bool | None] = {"order_id": order_id, "summary": summary}
    safety_pattern = r"(?<!\w)(?:" + "|".join(re.escape(term) for term in SAFETY_TERMS) + r")(?!\w)"
    legal_public_pattern = (
        r"(?<!\w)(?:" + "|".join(re.escape(term) for term in LEGAL_PUBLIC_TERMS) + r")(?!\w)"
    )
    safety_match = re.search(safety_pattern, text, flags=re.IGNORECASE) is not None
    legal_public_match = re.search(legal_public_pattern, text, flags=re.IGNORECASE) is not None
    priority = "urgent" if safety_match else triage.priority
    needs_human = triage.needs_human
    if safety_match:
        needs_human = True
    if legal_public_match:
        if priority not in {"high", "urgent"}:
            priority = "high"
        needs_human = True
    if safety_match or legal_public_match:
        updates.update(priority=priority, needs_human=needs_human)
    return triage.model_copy(update=updates)


def triage_message(text: str, model: BaseChatModel) -> TicketTriage:
    """Classify one message using the supplied model's structured output."""
    structured_model = model.with_structured_output(TicketTriage)
    triage = structured_model.invoke(mask_pii(text))
    return apply_priority_rules(triage, text)
