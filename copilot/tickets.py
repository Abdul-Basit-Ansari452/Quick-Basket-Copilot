"""Ticket desk contract backed by SQLAlchemy repositories."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from copilot.db import get_session_factory
from copilot.repositories import RefundRepository, TicketRepository
from copilot.safety import mask_pii
from copilot.triage import LEGAL_PUBLIC_TERMS, SAFETY_TERMS


REASONS: dict[str, str] = {
    "not_found": "normal",
    "asked_for_human": "normal",
    "refund_review": "high",
    "safety": "urgent",
    "legal": "high",
    "chat_flagged": "high",
    "tool_error": "normal",
}
STATUSES: tuple[str, ...] = (
    "open", "in_progress", "waiting_on_customer", "resolved", "closed",
)
MOVES: dict[str, frozenset[str]] = {
    "open": frozenset({"in_progress", "waiting_on_customer", "resolved"}),
    "in_progress": frozenset({"waiting_on_customer", "resolved"}),
    "waiting_on_customer": frozenset({"in_progress", "resolved"}),
    "resolved": frozenset({"closed", "in_progress"}),
    "closed": frozenset(),
}
HUMAN_PHRASES: tuple[str, ...] = (
    "human", "real person", "talk to someone", "talk to a person", "customer care",
    "manager", "agent se baat", "insaan se baat", "kisi se baat", "banday se baat",
)


def _contains_phrase(text: str, phrase: str) -> bool:
    """Match one configured phrase at word boundaries and across extra spaces."""
    parts = [re.escape(part) for part in phrase.split()]
    pattern = r"(?<!\w)" + r"\s+".join(parts) + r"(?!\w)"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def detect_handover(text: str) -> str | None:
    """Detect safety, legal/public complaint, then a request for a person."""
    if not isinstance(text, str):
        return None
    for phrase in SAFETY_TERMS:
        if _contains_phrase(text, phrase):
            return "safety"
    for phrase in LEGAL_PUBLIC_TERMS:
        if _contains_phrase(text, phrase):
            return "legal"
    for phrase in HUMAN_PHRASES:
        if _contains_phrase(text, phrase):
            return "asked_for_human"
    return None


def _priority_at_least(candidate: str | None, minimum: str) -> str:
    """Return the more urgent of the supplied priority and the reason floor."""
    ranks = {"low": 0, "normal": 1, "high": 2, "urgent": 3}
    if candidate is None or candidate not in ranks or ranks[candidate] < ranks[minimum]:
        return minimum
    return candidate


class TicketDesk:
    """Create and read persistent tickets through an injected session factory."""

    def __init__(self, session_factory: sessionmaker[Session] | None = None) -> None:
        factory = session_factory if session_factory is not None else get_session_factory()
        self._session_factory = factory
        self._tickets = TicketRepository(factory)
        self._refunds = RefundRepository(factory)

    def create(
        self,
        customer_id: str,
        reason: str,
        summary: str,
        category: str = "other",
        priority: str | None = None,
        order_id: str | None = None,
        chat_summary: str = "",
        refund: dict[str, Any] | None = None,
        language: str | None = None,
        needs_human: bool | None = None,
    ) -> dict[str, Any]:
        """Validate and persist a handover while preserving the ticket contract."""
        if not isinstance(customer_id, str) or not customer_id.strip():
            return {"ok": False, "error": "Customer ID is required."}
        if reason not in REASONS:
            return {"ok": False, "error": "Ticket reason is not allowed."}
        if category not in {"order_status", "refund", "delivery_problem", "product_question", "complaint", "other"}:
            return {"ok": False, "error": "Ticket category is not allowed."}
        if priority is not None and priority not in {"low", "normal", "high", "urgent"}:
            return {"ok": False, "error": "Ticket priority is not allowed."}

        safe_summary = mask_pii(summary) if isinstance(summary, str) else ""
        safe_chat_summary = mask_pii(chat_summary) if isinstance(chat_summary, str) else ""
        if not 1 <= len(safe_summary) <= 200:
            return {"ok": False, "error": "Ticket summary must be between 1 and 200 characters."}
        if len(safe_chat_summary) > 500:
            return {"ok": False, "error": "Ticket chat summary must be at most 500 characters."}
        if order_id is not None and (not isinstance(order_id, str) or not order_id.strip()):
            return {"ok": False, "error": "Order ID must be a non-empty string when provided."}
        if (language is None) != (needs_human is None):
            return {"ok": False, "error": "Triage language and needs_human must be provided together."}
        if language is not None and (not isinstance(language, str) or not language or len(language) > 80):
            return {"ok": False, "error": "Triage language is invalid."}
        if needs_human is not None and not isinstance(needs_human, bool):
            return {"ok": False, "error": "Triage needs_human must be a boolean."}

        refund_fields: dict[str, Any] = {
            "refund_sku": None,
            "refund_amount": None,
            "refund_reason": None,
        }
        if reason == "refund_review":
            if not isinstance(refund, dict):
                return {"ok": False, "error": "Refund review tickets require refund details."}
            sku = refund.get("sku")
            amount = refund.get("amount")
            refund_reason = refund.get("refund_reason")
            allowed_refund_reasons = {
                "damaged", "wrong_item", "missing", "expired", "not_working", "changed_mind",
            }
            if (
                not isinstance(sku, str) or not sku.strip()
                or not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0
                or refund_reason not in allowed_refund_reasons
            ):
                return {"ok": False, "error": "Refund review details are invalid."}
            refund_fields = {
                "refund_sku": sku,
                "refund_amount": amount,
                "refund_reason": refund_reason,
            }
        elif refund is not None:
            return {"ok": False, "error": "Refund details are only valid for refund review tickets."}

        safe_priority = _priority_at_least(priority, REASONS[reason])
        duplicate = self._tickets.find_active_duplicate(customer_id, order_id, reason)
        if duplicate is not None:
            return self._reuse_ticket(duplicate, safe_summary)
        try:
            record = self._tickets.create({
                "customer_id": customer_id,
                "order_id": order_id,
                "category": category,
                "priority": safe_priority,
                "status": "open",
                "reason": reason,
                "summary": safe_summary,
                "chat_summary": safe_chat_summary,
                "staff_reply": None,
                "internal_note": None,
                **refund_fields,
                "language": language,
                "needs_human": needs_human,
            })
        except IntegrityError:
            # The partial unique index is authoritative if concurrent creates race.
            duplicate = self._tickets.find_active_duplicate(customer_id, order_id, reason)
            if duplicate is not None:
                return self._reuse_ticket(duplicate, safe_summary)
            return {"ok": False, "error": "Ticket could not be saved."}
        except SQLAlchemyError:
            return {"ok": False, "error": "Ticket could not be saved."}
        return {
            "ok": True,
            "ticket_id": record["ticket_id"],
            "status": record["status"],
            "existing": False,
        }

    def _reuse_ticket(self, record: dict[str, Any], note: str) -> dict[str, Any]:
        """Append a note to the active match and preserve its public response."""
        note_result = self.add_note(record["ticket_id"], note)
        if not note_result["ok"]:
            return {"ok": False, "error": "Existing ticket could not be updated."}
        current = self.get(record["ticket_id"])
        return {
            "ok": True,
            "ticket_id": record["ticket_id"],
            "status": current["status"] if current is not None else record["status"],
            "existing": True,
        }

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        """Return every staff-side field for one ticket or ``None``."""
        return self._tickets.get(ticket_id)

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        """Return only the owner's T10 public projection."""
        return self._tickets.for_customer(customer_id)

    def open_tickets(self) -> list[dict[str, Any]]:
        """Return the active queue sorted by urgency and age."""
        return self._tickets.open_tickets()

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return all staff ticket records."""
        return self._tickets.all()

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return all completed refund records."""
        return self._refunds.all()

    def add_note(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Append an internal staff note without exposing it to customer projections."""
        try:
            if not self._tickets.add_note(ticket_id, text):
                return {"ok": False, "error": "Ticket was not found."}
        except SQLAlchemyError:
            return {"ok": False, "error": "Ticket note could not be saved."}
        return {"ok": True}

    def set_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        """Apply one T3 transition without partially changing forbidden requests."""
        if status not in STATUSES:
            return {"ok": False, "error": "Ticket status is not allowed."}
        try:
            result = self._tickets.set_status(ticket_id, status, MOVES)
        except SQLAlchemyError:
            return {"ok": False, "error": "Ticket status could not be updated."}
        if result == "missing":
            return {"ok": False, "error": "Ticket was not found."}
        if result == "forbidden":
            return {"ok": False, "error": "Ticket status transition is not allowed."}
        return {"ok": True}
