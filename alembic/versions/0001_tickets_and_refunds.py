"""Create durable ticket and completed-refund tables.

Revision ID: 0001_tickets_refunds
Revises:
Create Date: 2026-12-23
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0001_tickets_refunds"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create Feature 6 records and durable uniqueness/validation constraints."""
    op.create_table(
        "tickets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ticket_id", sa.String(length=20), nullable=False),
        sa.Column("customer_id", sa.String(length=100), nullable=False),
        sa.Column("order_id", sa.String(length=100), nullable=True),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("summary", sa.String(length=200), nullable=False),
        sa.Column("chat_summary", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("staff_reply", sa.Text(), nullable=True),
        sa.Column("internal_note", sa.Text(), nullable=True),
        sa.Column("refund_sku", sa.String(length=100), nullable=True),
        sa.Column("refund_amount", sa.Integer(), nullable=True),
        sa.Column("refund_reason", sa.String(length=40), nullable=True),
        sa.Column("language", sa.String(length=80), nullable=True),
        sa.Column("needs_human", sa.Boolean(), nullable=True),
        sa.CheckConstraint(
            "category IN ('order_status', 'refund', 'delivery_problem', 'product_question', 'complaint', 'other')",
            name="ck_tickets_category",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'normal', 'high', 'urgent')", name="ck_tickets_priority"
        ),
        sa.CheckConstraint(
            "status IN ('open', 'in_progress', 'waiting_on_customer', 'resolved', 'closed')",
            name="ck_tickets_status",
        ),
        sa.CheckConstraint(
            "reason IN ('not_found', 'asked_for_human', 'refund_review', 'safety', 'legal', 'chat_flagged', 'tool_error')",
            name="ck_tickets_reason",
        ),
        sa.CheckConstraint("length(summary) BETWEEN 1 AND 200", name="ck_tickets_summary_length"),
        sa.CheckConstraint("length(chat_summary) <= 500", name="ck_tickets_chat_summary_length"),
        sa.CheckConstraint(
            "(reason = 'refund_review' AND refund_sku IS NOT NULL AND refund_amount IS NOT NULL AND refund_reason IS NOT NULL) OR "
            "(reason <> 'refund_review' AND refund_sku IS NULL AND refund_amount IS NULL AND refund_reason IS NULL)",
            name="ck_tickets_refund_payload",
        ),
        sa.CheckConstraint(
            "(language IS NULL AND needs_human IS NULL) OR (language IS NOT NULL AND needs_human IS NOT NULL)",
            name="ck_tickets_triage_pair",
        ),
        sa.CheckConstraint(
            "refund_reason IS NULL OR refund_reason IN ('damaged', 'wrong_item', 'missing', 'expired', 'not_working', 'changed_mind')",
            name="ck_tickets_refund_reason",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ticket_id"),
    )
    op.create_index("ix_tickets_customer_id", "tickets", ["customer_id"], unique=False)
    op.create_index(
        "uq_tickets_customer_order_active",
        "tickets",
        ["customer_id", "order_id"],
        unique=True,
        postgresql_where=sa.text(
            "order_id IS NOT NULL AND status IN ('open', 'in_progress', 'waiting_on_customer')"
        ),
        sqlite_where=sa.text(
            "order_id IS NOT NULL AND status IN ('open', 'in_progress', 'waiting_on_customer')"
        ),
    )
    op.create_index(
        "uq_tickets_customer_reason_no_order_active",
        "tickets",
        ["customer_id", "reason"],
        unique=True,
        postgresql_where=sa.text(
            "order_id IS NULL AND status IN ('open', 'in_progress', 'waiting_on_customer')"
        ),
        sqlite_where=sa.text(
            "order_id IS NULL AND status IN ('open', 'in_progress', 'waiting_on_customer')"
        ),
    )

    op.create_table(
        "refunds",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("refund_id", sa.String(length=20), nullable=False),
        sa.Column("customer_id", sa.String(length=100), nullable=False),
        sa.Column("order_id", sa.String(length=100), nullable=False),
        sa.Column("sku", sa.String(length=100), nullable=False),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("ticket_id", sa.String(length=20), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "reason IN ('damaged', 'wrong_item', 'missing', 'expired', 'not_working', 'changed_mind')",
            name="ck_refunds_reason",
        ),
        sa.CheckConstraint("amount > 0", name="ck_refunds_positive_amount"),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.ticket_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("refund_id"),
        sa.UniqueConstraint("order_id", "sku", name="uq_refunds_order_sku"),
        sa.UniqueConstraint("ticket_id"),
    )
    op.create_index("ix_refunds_customer_id", "refunds", ["customer_id"], unique=False)


def downgrade() -> None:
    """Drop only Feature 6 objects in dependency-safe order."""
    op.drop_index("ix_refunds_customer_id", table_name="refunds")
    op.drop_table("refunds")
    op.drop_index("uq_tickets_customer_reason_no_order_active", table_name="tickets")
    op.drop_index("uq_tickets_customer_order_active", table_name="tickets")
    op.drop_index("ix_tickets_customer_id", table_name="tickets")
    op.drop_table("tickets")
