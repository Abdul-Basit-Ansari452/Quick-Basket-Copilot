"""SQLAlchemy models for durable Feature 6 tickets and paid refunds."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from copilot.db import Base


def _utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Ticket(Base):
    """Support handover record; public IDs remain stable across restarts."""

    __tablename__ = "tickets"
    __table_args__ = (
        CheckConstraint(
            "category IN ('order_status', 'refund', 'delivery_problem', "
            "'product_question', 'complaint', 'other')",
            name="ck_tickets_category",
        ),
        CheckConstraint(
            "priority IN ('low', 'normal', 'high', 'urgent')",
            name="ck_tickets_priority",
        ),
        CheckConstraint(
            "status IN ('open', 'in_progress', 'waiting_on_customer', 'resolved', 'closed')",
            name="ck_tickets_status",
        ),
        CheckConstraint(
            "reason IN ('not_found', 'asked_for_human', 'refund_review', 'safety', "
            "'legal', 'chat_flagged', 'tool_error')",
            name="ck_tickets_reason",
        ),
        CheckConstraint(
            "length(summary) BETWEEN 1 AND 200",
            name="ck_tickets_summary_length",
        ),
        CheckConstraint(
            "length(chat_summary) <= 500",
            name="ck_tickets_chat_summary_length",
        ),
        CheckConstraint(
            "(reason = 'refund_review' AND refund_sku IS NOT NULL "
            "AND refund_amount IS NOT NULL AND refund_reason IS NOT NULL) OR "
            "(reason <> 'refund_review' AND refund_sku IS NULL "
            "AND refund_amount IS NULL AND refund_reason IS NULL)",
            name="ck_tickets_refund_payload",
        ),
        CheckConstraint(
            "(language IS NULL AND needs_human IS NULL) OR "
            "(language IS NOT NULL AND needs_human IS NOT NULL)",
            name="ck_tickets_triage_pair",
        ),
        CheckConstraint(
            "refund_reason IS NULL OR refund_reason IN "
            "('damaged', 'wrong_item', 'missing', 'expired', 'not_working', 'changed_mind')",
            name="ck_tickets_refund_reason",
        ),
        Index(
            "uq_tickets_customer_order_active",
            "customer_id",
            "order_id",
            unique=True,
            postgresql_where=text(
                "order_id IS NOT NULL AND status IN "
                "('open', 'in_progress', 'waiting_on_customer')"
            ),
            sqlite_where=text(
                "order_id IS NOT NULL AND status IN "
                "('open', 'in_progress', 'waiting_on_customer')"
            ),
        ),
        Index(
            "uq_tickets_customer_reason_no_order_active",
            "customer_id",
            "reason",
            unique=True,
            postgresql_where=text(
                "order_id IS NULL AND status IN "
                "('open', 'in_progress', 'waiting_on_customer')"
            ),
            sqlite_where=text(
                "order_id IS NULL AND status IN "
                "('open', 'in_progress', 'waiting_on_customer')"
            ),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    customer_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    order_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="open")
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(String(200), nullable=False)
    chat_summary: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )
    staff_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    refund_sku: Mapped[str | None] = mapped_column(String(100), nullable=True)
    refund_amount: Mapped[int | None] = mapped_column(Integer, nullable=True)
    refund_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    language: Mapped[str | None] = mapped_column(String(80), nullable=True)
    needs_human: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    refund: Mapped[Refund | None] = relationship(
        "Refund", back_populates="ticket", uselist=False
    )


class Refund(Base):
    """Completed refund payment only; pending/rejected requests are tickets."""

    __tablename__ = "refunds"
    __table_args__ = (
        UniqueConstraint("order_id", "sku", name="uq_refunds_order_sku"),
        CheckConstraint(
            "reason IN ('damaged', 'wrong_item', 'missing', 'expired', 'not_working', 'changed_mind')",
            name="ck_refunds_reason",
        ),
        CheckConstraint("amount > 0", name="ck_refunds_positive_amount"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    refund_id: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    customer_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    order_id: Mapped[str] = mapped_column(String(100), nullable=False)
    sku: Mapped[str] = mapped_column(String(100), nullable=False)
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    ticket_id: Mapped[str | None] = mapped_column(
        String(20), ForeignKey("tickets.ticket_id", ondelete="RESTRICT"), nullable=True, unique=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    ticket: Mapped[Ticket | None] = relationship("Ticket", back_populates="refund")
