"""Transaction-scoped repositories for ticket and completed refund records."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from copilot.db import session_scope
from copilot.models import Refund, Ticket


def ticket_record(ticket: Ticket) -> dict[str, Any]:
    """Return the complete staff-side ticket record without ORM internals."""
    return {
        "ticket_id": ticket.ticket_id,
        "customer_id": ticket.customer_id,
        "order_id": ticket.order_id,
        "category": ticket.category,
        "priority": ticket.priority,
        "status": ticket.status,
        "reason": ticket.reason,
        "summary": ticket.summary,
        "chat_summary": ticket.chat_summary,
        "created_at": ticket.created_at,
        "updated_at": ticket.updated_at,
        "staff_reply": ticket.staff_reply,
        "internal_note": ticket.internal_note,
        "refund_sku": ticket.refund_sku,
        "refund_amount": ticket.refund_amount,
        "refund_reason": ticket.refund_reason,
        "language": ticket.language,
        "needs_human": ticket.needs_human,
    }


def refund_record(refund: Refund) -> dict[str, Any]:
    """Return the complete paid-refund record as a plain dictionary."""
    return {
        "refund_id": refund.refund_id,
        "customer_id": refund.customer_id,
        "order_id": refund.order_id,
        "sku": refund.sku,
        "reason": refund.reason,
        "amount": refund.amount,
        "ticket_id": refund.ticket_id,
        "created_at": refund.created_at,
    }


class TicketRepository:
    """Queries and mutations for durable ticket rows."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def create(self, values: dict[str, Any]) -> dict[str, Any]:
        """Insert one ticket and derive its public number from its generated key."""
        provisional_id = f"T-{uuid4().hex[:16]}"
        with session_scope(self._session_factory) as session:
            ticket = Ticket(ticket_id=provisional_id, **values)
            session.add(ticket)
            session.flush()
            ticket.ticket_id = f"T-{ticket.id:04d}"
            session.flush()
            return ticket_record(ticket)

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        """Return one complete ticket by its public number."""
        with self._session_factory() as session:
            ticket = session.scalar(select(Ticket).where(Ticket.ticket_id == ticket_id))
            return ticket_record(ticket) if ticket is not None else None

    def find_active_duplicate(
        self, customer_id: str, order_id: str | None, reason: str,
    ) -> dict[str, Any] | None:
        """Find a T7 active match in exactly one of the approved duplicate scopes."""
        statement = select(Ticket).where(
            Ticket.customer_id == customer_id,
            Ticket.status.in_(("open", "in_progress", "waiting_on_customer")),
        )
        if order_id is not None:
            statement = statement.where(Ticket.order_id == order_id)
        else:
            statement = statement.where(Ticket.order_id.is_(None), Ticket.reason == reason)
        with self._session_factory() as session:
            ticket = session.scalar(statement.order_by(Ticket.created_at, Ticket.id))
            return ticket_record(ticket) if ticket is not None else None

    def all(self) -> list[dict[str, Any]]:
        """Return ticket rows ordered by creation time and internal key."""
        with self._session_factory() as session:
            tickets = session.scalars(select(Ticket).order_by(Ticket.created_at, Ticket.id))
            return [ticket_record(ticket) for ticket in tickets]

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        """Return only the T10 customer-visible projection for one owner."""
        with self._session_factory() as session:
            tickets = session.scalars(
                select(Ticket)
                .where(Ticket.customer_id == customer_id)
                .order_by(Ticket.created_at, Ticket.id)
            )
            return [
                {
                    "ticket_id": ticket.ticket_id,
                    "status": ticket.status,
                    "summary": ticket.summary,
                    "order_id": ticket.order_id,
                    "staff_reply": ticket.staff_reply,
                }
                for ticket in tickets
            ]

    def open_tickets(self) -> list[dict[str, Any]]:
        """Return active tickets with higher urgency first and oldest first."""
        ranks = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
        with self._session_factory() as session:
            tickets = session.scalars(
                select(Ticket)
                .where(Ticket.status.in_(("open", "in_progress", "waiting_on_customer")))
                .order_by(Ticket.created_at, Ticket.id)
            )
            ordered = list(tickets)
            ordered.sort(key=lambda item: (ranks[item.priority], item.created_at, item.id))
            return [ticket_record(ticket) for ticket in ordered]

    def add_note(self, ticket_id: str, text: str) -> bool:
        """Append a masked staff-only note and update the record timestamp."""
        from copilot.safety import mask_pii

        with session_scope(self._session_factory) as session:
            ticket = session.scalar(select(Ticket).where(Ticket.ticket_id == ticket_id))
            if ticket is None:
                return False
            safe_note = mask_pii(text)
            ticket.internal_note = (
                f"{ticket.internal_note}\n{safe_note}" if ticket.internal_note else safe_note
            )
            ticket.updated_at = datetime.now(timezone.utc)
            return True

    def set_status(
        self,
        ticket_id: str,
        status: str,
        allowed_moves: dict[str, frozenset[str]],
    ) -> str:
        """Atomically transition a ticket, returning missing/forbidden/success."""
        with session_scope(self._session_factory) as session:
            ticket = session.scalar(select(Ticket).where(Ticket.ticket_id == ticket_id))
            if ticket is None:
                return "missing"
            if status not in allowed_moves.get(ticket.status, frozenset()):
                return "forbidden"
            ticket.status = status
            ticket.updated_at = datetime.now(timezone.utc)
            return "updated"

    def set_staff_reply(
        self,
        ticket_id: str,
        text: str,
        allowed_moves: dict[str, frozenset[str]],
    ) -> str:
        """Save a PII-masked staff reply and move the ticket to waiting on customer."""
        from copilot.safety import mask_pii

        with session_scope(self._session_factory) as session:
            ticket = session.scalar(select(Ticket).where(Ticket.ticket_id == ticket_id))
            if ticket is None:
                return "missing"
            next_status = "waiting_on_customer"
            if next_status not in allowed_moves.get(ticket.status, frozenset()):
                return "forbidden"
            ticket.staff_reply = mask_pii(text)
            ticket.status = next_status
            ticket.updated_at = datetime.now(timezone.utc)
            return "updated"


class RefundRepository:
    """Queries and inserts for completed refund payments."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def all(self) -> list[dict[str, Any]]:
        """Return paid refund records in creation order."""
        with self._session_factory() as session:
            refunds = session.scalars(select(Refund).order_by(Refund.created_at, Refund.id))
            return [refund_record(refund) for refund in refunds]

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return paid refunds using the Store repository protocol name."""
        return self.all()

    def has_item(self, order_id: str, sku: str) -> bool:
        """Return whether the order line already has a completed refund."""
        with self._session_factory() as session:
            return session.scalar(
                select(Refund.id).where(Refund.order_id == order_id, Refund.sku == sku)
            ) is not None

    def save_paid(self, row: dict[str, Any], session: Session | None = None) -> dict[str, Any]:
        """Persist one Store-approved refund, optionally in a caller transaction."""
        provisional_id = f"R-{uuid4().hex[:16]}"
        if session is not None:
            refund = Refund(refund_id=provisional_id, **row)
            session.add(refund)
            session.flush()
            refund.refund_id = f"RF-{refund.id:04d}"
            session.flush()
            return {"ok": True, "refund_id": refund.refund_id, "amount": refund.amount}
        try:
            with session_scope(self._session_factory) as session:
                refund = Refund(refund_id=provisional_id, **row)
                session.add(refund)
                session.flush()
                refund.refund_id = f"RF-{refund.id:04d}"
                session.flush()
                saved = {
                    "refund_id": refund.refund_id,
                    "customer_id": refund.customer_id,
                    "order_id": refund.order_id,
                    "sku": refund.sku,
                    "reason": refund.reason,
                    "amount": refund.amount,
                    "ticket_id": refund.ticket_id,
                    "created_at": refund.created_at,
                }
            return {"ok": True, "refund_id": saved["refund_id"], "amount": saved["amount"]}
        except IntegrityError:
            return {"ok": False, "error": "Item line was already refunded."}
