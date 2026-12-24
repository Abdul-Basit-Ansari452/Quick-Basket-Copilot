"""RED contract tests for Phase 2 Feature 6; all default cases stay offline."""

from __future__ import annotations

from datetime import datetime, timezone
import importlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

import copilot.config as config
from copilot.store import Store
from tests.fakes import FakeChatModel
from tests.test_customer_agent import FakeDesk, FakeSearch, sample_customers


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


@pytest.fixture(autouse=True)
def disable_external_tracing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tracing off; fake clients and ASGI TestClient avoid service requests."""
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)


def _feature6_module(name: str) -> Any:
    """Report missing Feature 6 modules as test failures, not collection errors."""
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name == name:
            pytest.fail(f"Expected Feature 6 implementation module {name} is not present yet.")
        raise


class _MissingFeature6Stack:
    """Turn an absent fixture dependency into a RED failure inside the test body."""

    def __iter__(self):
        raise AssertionError(
            "Feature 6 RED requirement is not implemented: copilot.db/models/tickets are missing."
        )


@pytest.fixture
def ticket_stack(tmp_path: Path) -> tuple[Any, Any, Any]:
    """Build a disposable SQLAlchemy SQLite test double; production remains PostgreSQL."""
    try:
        db = importlib.import_module("copilot.db")
        models = importlib.import_module("copilot.models")
        tickets = importlib.import_module("copilot.tickets")
    except ModuleNotFoundError as exc:
        if exc.name in {"copilot.db", "copilot.models", "copilot.tickets"}:
            return _MissingFeature6Stack()  # type: ignore[return-value]
        raise
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine("sqlite+pysqlite:///:memory:")
    db.Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    desk = tickets.TicketDesk(session_factory=factory, log_path=tmp_path / "tickets.jsonl")
    return desk, tickets, engine


def _create_ticket(desk: Any, **overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "customer_id": "C-101",
        "reason": "asked_for_human",
        "summary": "Customer requested help",
        "category": "other",
        "priority": "normal",
        "order_id": None,
        "chat_summary": "Customer requested help",
    }
    values.update(overrides)
    return desk.create(**values)


def _move_to(desk: Any, ticket_id: str, status: str) -> None:
    paths = {
        "open": [],
        "in_progress": ["in_progress"],
        "waiting_on_customer": ["waiting_on_customer"],
        "resolved": ["resolved"],
        "closed": ["resolved", "closed"],
    }
    for next_status in paths[status]:
        result = desk.set_status(ticket_id, next_status)
        assert result["ok"], result


def test_T1a_neon_engine_configuration_is_lazy_and_credential_safe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []
    sentinel = object()
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/quickbasket_test")
    monkeypatch.setattr(config, "create_engine", lambda url, **kwargs: calls.append((url, kwargs)) or sentinel)

    engine = config.get_database_engine()

    assert engine is sentinel
    assert calls == [("postgresql+psycopg://localhost/quickbasket_test", {"pool_pre_ping": True})]


def test_T1c_database_unit_of_work_rolls_back_after_exception() -> None:
    db = _feature6_module("copilot.db")
    models = _feature6_module("copilot.models")
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine("sqlite+pysqlite:///:memory:")
    db.Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with pytest.raises(RuntimeError, match="simulated repository failure"):
        with db.session_scope(factory) as session:
            session.add(models.Ticket(
                ticket_id="T-9999", customer_id="C-101", order_id=None,
                category="other", priority="normal", status="open",
                reason="asked_for_human", summary="Rollback check",
                chat_summary="", staff_reply=None, internal_note=None,
            ))
            session.flush()
            raise RuntimeError("simulated repository failure")

    with factory() as session:
        assert session.query(models.Ticket).filter_by(ticket_id="T-9999").first() is None
    engine.dispose()


@pytest.mark.local_postgres
@pytest.mark.skipif(
    os.environ.get("RUN_LOCAL_POSTGRES_TESTS") != "1",
    reason="opt in only with a disposable loopback PostgreSQL TEST_DATABASE_URL",
)
def test_T1b_local_postgres_migration_persists_records_across_sessions(tmp_path: Path) -> None:
    database_url = os.environ.get("TEST_DATABASE_URL", "")
    parsed = urlsplit(database_url)
    assert parsed.scheme == "postgresql+psycopg", "Use a local PostgreSQL URL; never use Neon."
    assert parsed.hostname in LOCAL_HOSTS, "Refusing to connect to non-local PostgreSQL."

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    db = _feature6_module("copilot.db")
    models = _feature6_module("copilot.models")
    tickets = _feature6_module("copilot.tickets")
    alembic = Config(str(ROOT / "alembic.ini"))
    alembic.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(alembic, "head")
    engine = create_engine(database_url, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    first = tickets.TicketDesk(session_factory=factory, log_path=tmp_path / "tickets.jsonl")
    created = _create_ticket(first, summary="Local persistence check")
    assert created["ok"]
    second = tickets.TicketDesk(session_factory=factory, log_path=tmp_path / "tickets.jsonl")
    assert second.get(created["ticket_id"])["summary"] == "Local persistence check"
    refund = models.Refund(
        refund_id="RF-0001",
        customer_id="C-101",
        order_id="QB-1001",
        sku="F-102",
        reason="damaged",
        amount=520,
        ticket_id=None,
    )
    with factory() as session:
        session.add(refund)
        session.commit()
    with factory() as session:
        persisted_refund = session.query(models.Refund).filter_by(refund_id="RF-0001").one()
        assert persisted_refund.order_id == "QB-1001"
        assert persisted_refund.sku == "F-102"
        assert persisted_refund.amount == 520
    engine.dispose()
    del db


def test_T2a_ticket_and_refund_ticket_preserve_required_fields(ticket_stack: tuple[Any, Any, Any]) -> None:
    desk, _, _ = ticket_stack
    ticket = _create_ticket(
        desk,
        customer_id="C-101",
        order_id="QB-1001",
        reason="refund_review",
        summary="Refund review for G-201",
        category="refund",
        priority="high",
        chat_summary="Refund request for an item",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
        language="english",
        needs_human=True,
    )

    assert ticket["ok"] is True
    record = desk.get(ticket["ticket_id"])
    assert record is not None
    assert record["ticket_id"] == "T-0001"
    assert record["customer_id"] == "C-101"
    assert record["order_id"] == "QB-1001"
    assert record["category"] == "refund"
    assert record["priority"] == "high"
    assert record["status"] == "open"
    assert record["reason"] == "refund_review"
    assert record["summary"] == "Refund review for G-201"
    assert record["refund_sku"] == "G-201"
    assert record["refund_amount"] == 2350
    assert record["refund_reason"] == "damaged"
    assert record["language"] == "english"
    assert record["needs_human"] is True
    assert record["created_at"] is not None and record["updated_at"] is not None


def test_T2b_ticket_constraints_validate_fields_and_mask_chat_summary(ticket_stack: tuple[Any, Any, Any]) -> None:
    desk, _, engine = ticket_stack
    for invalid in (
        {"summary": ""},
        {"summary": "x" * 201},
        {"category": "unapproved"},
        {"priority": "critical"},
        {"reason": "unapproved"},
        {"chat_summary": "x" * 501},
    ):
        result = _create_ticket(desk, **invalid)
        assert result["ok"] is False
    models = _feature6_module("copilot.models")
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import sessionmaker

    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with pytest.raises(IntegrityError):
        with factory.begin() as session:
            session.add(models.Ticket(
                ticket_id="T-9000", customer_id="C-900", order_id=None,
                category="other", priority="normal", status="unapproved",
                reason="asked_for_human", summary="Invalid status", chat_summary="",
                staff_reply=None, internal_note=None,
            ))
    safe = _create_ticket(desk, chat_summary="Call me at 0300-1234567")
    assert safe["ok"] is True
    saved = desk.get(safe["ticket_id"])["chat_summary"]
    assert "0300-1234567" not in saved
    assert "[PHONE]" in saved


def test_T2c_refund_ticket_relationship_and_duplicate_line_constraints_are_defined() -> None:
    db = _feature6_module("copilot.db")
    models = _feature6_module("copilot.models")
    from sqlalchemy import create_engine

    engine = create_engine("sqlite+pysqlite:///:memory:")
    db.Base.metadata.create_all(engine)
    refund_table = models.Refund.__table__
    foreign_keys = {foreign_key.target_fullname for foreign_key in refund_table.foreign_keys}
    unique_columns = {
        tuple(constraint.columns.keys())
        for constraint in refund_table.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    }
    unique_columns.update(
        tuple(index.columns.keys())
        for index in refund_table.indexes
        if index.unique
    )

    assert "tickets.ticket_id" in foreign_keys
    assert ("order_id", "sku") in unique_columns
    assert models.Ticket.refund.property.uselist is False
    assert models.Refund.ticket.property.uselist is False
    assert any(
        index.unique and index.dialect_options["postgresql"].get("where") is not None
        for index in models.Ticket.__table__.indexes
    )
    engine.dispose()


def test_T3a_every_allowed_status_transition_succeeds(ticket_stack: tuple[Any, Any, Any]) -> None:
    desk, tickets, engine = ticket_stack
    models = _feature6_module("copilot.models")
    from sqlalchemy import update

    expected = {
        "open": {"in_progress", "waiting_on_customer", "resolved"},
        "in_progress": {"waiting_on_customer", "resolved"},
        "waiting_on_customer": {"in_progress", "resolved"},
        "resolved": {"closed", "in_progress"},
        "closed": set(),
    }
    assert {key: set(value) for key, value in tickets.MOVES.items()} == expected
    ticket_number = 0
    for source, destinations in expected.items():
        for destination in destinations:
            ticket_number += 1
            created = _create_ticket(
                desk, order_id=f"QB-T3-{ticket_number:04d}",
                summary=f"Transition {source} to {destination}",
            )
            _move_to(desk, created["ticket_id"], source)
            sentinel_time = datetime(2000, 1, 1)
            with engine.begin() as connection:
                connection.execute(
                    update(models.Ticket)
                    .where(models.Ticket.ticket_id == created["ticket_id"])
                    .values(updated_at=sentinel_time)
                )
            result = desk.set_status(created["ticket_id"], destination)
            assert result["ok"], result
            updated = desk.get(created["ticket_id"])
            assert updated["status"] == destination
            assert updated["updated_at"].replace(tzinfo=None) != sentinel_time


def test_T3b_forbidden_transitions_and_closed_status_are_unchanged(ticket_stack: tuple[Any, Any, Any]) -> None:
    desk, tickets, engine = ticket_stack
    models = _feature6_module("copilot.models")
    from sqlalchemy import update
    statuses = set(tickets.STATUSES)
    ticket_number = 0
    for source in statuses:
        for destination in statuses - set(tickets.MOVES[source]):
            ticket_number += 1
            created = _create_ticket(
                desk, order_id=f"QB-T3B-{ticket_number:04d}",
                summary=f"Invalid transition from {source}",
            )
            _move_to(desk, created["ticket_id"], source)
            sentinel_time = datetime(2000, 1, 1)
            with engine.begin() as connection:
                connection.execute(
                    update(models.Ticket)
                    .where(models.Ticket.ticket_id == created["ticket_id"])
                    .values(updated_at=sentinel_time)
                )
            result = desk.set_status(created["ticket_id"], destination)
            assert result["ok"] is False
            unchanged = desk.get(created["ticket_id"])
            assert unchanged["status"] == source
            assert unchanged["updated_at"] == sentinel_time
    closed = _create_ticket(
        desk, order_id="QB-T3B-CLOSED", summary="Closed status is final",
    )
    _move_to(desk, closed["ticket_id"], "closed")
    assert not tickets.MOVES["closed"]


def test_T4a_ticket_reason_floor_and_higher_triage_priority_are_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    customer_agent = importlib.import_module("copilot.customer_agent")
    desk = FakeDesk()
    minimums = {
        "not_found": "normal",
        "asked_for_human": "normal",
        "refund_review": "high",
        "safety": "urgent",
        "legal": "high",
        "chat_flagged": "high",
        "tool_error": "normal",
    }
    triage_results = [
        SimpleNamespace(
            category="other", priority="low", language="english", order_id=None,
            summary=reason, needs_human=False,
        )
        for reason in minimums
    ] + [SimpleNamespace(
        category="complaint", priority="urgent", language="english", order_id=None,
        summary="Urgent issue", needs_human=True,
    )]
    monkeypatch.setattr(customer_agent, "triage_message", lambda text, model: triage_results.pop(0))

    for reason in minimums:
        customer_agent._create_customer_ticket(
            model=object(), desk=desk, customers=sample_customers(), customer_id="C-101",
            reason=reason, summary=f"T4 reason {reason}",
        )
    customer_agent._create_customer_ticket(
        model=object(), desk=desk, customers=sample_customers(), customer_id="C-101",
        reason="asked_for_human", summary="Urgent issue",
    )

    assert [created["priority"] for created in desk.created] == [
        *minimums.values(), "urgent",
    ]


def test_T5a_handover_phrases_ignore_case_and_extra_whitespace() -> None:
    tickets = _feature6_module("copilot.tickets")
    phrases = (
        "human", "real person", "talk to someone", "talk to a person", "customer care",
        "manager", "agent se baat", "insaan se baat", "kisi se baat", "banday se baat",
    )
    for phrase in phrases:
        with_extra_spaces = phrase.replace(" ", "   ").upper()
        assert tickets.detect_handover(f"  Please   {with_extra_spaces}   ") == "asked_for_human"
    assert tickets.detect_handover("Please help with my order") is None
    assert tickets.detect_handover("I smell smoke and need a manager") == "safety"
    assert tickets.detect_handover("I will contact a lawyer and customer care") == "legal"


def test_T6a_customer_ticket_creation_uses_r19_r23_triage_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    customer_agent = importlib.import_module("copilot.customer_agent")
    from copilot.triage import TicketTriage

    triage = TicketTriage(
        category="refund", priority="high", language="english", order_id="QB-1001",
        summary="Damaged grocery item", needs_human=True,
    )
    calls: list[tuple[str, Any]] = []
    monkeypatch.setattr(customer_agent, "triage_message", lambda text, model: calls.append((text, model)) or triage)
    desk = FakeDesk()
    result = customer_agent._create_customer_ticket(
        model=object(), desk=desk, customers=sample_customers(), customer_id="C-101",
        reason="asked_for_human", summary="Please help about QB-1001",
    )

    assert len(calls) == 1
    assert result["ok"] is True
    assert desk.created[0]["category"] == "refund"
    assert desk.created[0]["priority"] == "high"
    assert desk.created[0]["order_id"] == "QB-1001"
    assert desk.created[0]["summary"] == "Damaged grocery item"
    assert desk.created[0]["language"] == "english"
    assert desk.created[0]["needs_human"] is True
    assert triage.language == "english" and triage.needs_human is True


def test_T6b_triage_failure_keeps_ticket_with_nullable_triage_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    customer_agent = importlib.import_module("copilot.customer_agent")
    monkeypatch.setattr(
        customer_agent, "triage_message",
        lambda text, model: (_ for _ in ()).throw(RuntimeError("fake triage failure")),
    )
    desk = FakeDesk()

    result = customer_agent._create_customer_ticket(
        model=object(), desk=desk, customers=sample_customers(), customer_id="C-101",
        reason="asked_for_human", summary="Please help me",
    )

    assert result["ok"] is True
    assert len(desk.created) == 1
    assert desk.created[0]["reason"] == "asked_for_human"
    assert desk.created[0]["priority"] == "normal"
    assert desk.created[0]["language"] is None
    assert desk.created[0]["needs_human"] is None


def test_T7a_duplicate_order_handover_adds_note_and_reuses_ticket(ticket_stack: tuple[Any, Any, Any]) -> None:
    desk, _, _ = ticket_stack
    first = _create_ticket(desk, order_id="QB-1001", summary="Rider update")
    second = _create_ticket(desk, order_id="QB-1001", summary="Second rider update")

    assert first["ticket_id"] == second["ticket_id"]
    assert second["existing"] is True
    assert desk.get(first["ticket_id"])["internal_note"]


def test_T7b_no_order_deduplication_is_customer_and_reason_scoped(ticket_stack: tuple[Any, Any, Any]) -> None:
    desk, _, _ = ticket_stack
    first = _create_ticket(desk, reason="not_found", summary="Policy answer missing")
    duplicate = _create_ticket(desk, reason="not_found", summary="Policy still missing")
    another_reason = _create_ticket(desk, reason="asked_for_human", summary="Human request")
    another_customer = _create_ticket(
        desk, customer_id="C-102", reason="not_found", summary="Policy answer missing",
    )

    assert first["ticket_id"] == duplicate["ticket_id"]
    assert another_reason["ticket_id"] != first["ticket_id"]
    assert another_customer["ticket_id"] != first["ticket_id"]


def test_T7a_concurrent_duplicate_insert_rereads_and_reuses_committed_ticket(
    ticket_stack: tuple[Any, Any, Any], monkeypatch: pytest.MonkeyPatch,
) -> None:
    desk, _, _ = ticket_stack
    real_create = desk._tickets.create

    def simulate_winning_insert(values: dict[str, Any]) -> dict[str, Any]:
        real_create(values)
        return real_create(values)

    monkeypatch.setattr(desk._tickets, "create", simulate_winning_insert)
    result = _create_ticket(
        desk, order_id="QB-RACE-1", reason="asked_for_human", summary="Race request",
    )

    assert result["ok"] is True
    assert result["existing"] is True
    assert len(desk.open_tickets()) == 1
    assert desk.get(result["ticket_id"])["internal_note"] == "Race request"


def test_T8a_ineligible_or_foreign_refund_creates_no_record_or_ticket(tmp_path: Path) -> None:
    customer_agent = importlib.import_module("copilot.customer_agent")
    store = Store(data_dir=DATA, today="2026-12-21")
    desk = FakeDesk()
    model = FakeChatModel(replies=[
        AIMessage(content="", tool_calls=[{"name": "request_refund", "args": {
            "order_id": "QB-1001", "sku": "F-102", "reason": "not_a_reason"}, "id": "ineligible"}]),
        AIMessage(content="That refund is not eligible."),
    ])
    agent = customer_agent.build_customer_agent(
        model, store, desk, FakeSearch(), sample_customers(), log_path=tmp_path / "t8a.jsonl",
    )

    customer_agent.chat_once(agent, "C-101", "ineligible", "Request an invalid refund")

    assert store.list_refunds() == []
    assert desk.created == []


class MemoryRefundRepository:
    """Persistent-repository fake shared by distinct Store instances."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def has_item(self, order_id: str, sku: str) -> bool:
        return any(row["order_id"] == order_id and row["sku"] == sku for row in self.rows)

    def save_paid(self, row: dict[str, Any]) -> dict[str, Any]:
        if self.has_item(row["order_id"], row["sku"]):
            return {"ok": False, "error": "Item line was already refunded."}
        saved = {**row, "refund_id": f"RF-{len(self.rows) + 1:04d}"}
        self.rows.append(saved)
        return {"ok": True, "refund_id": saved["refund_id"], "amount": saved["amount"]}

    def list_refunds(self) -> list[dict[str, Any]]:
        return list(self.rows)


def test_T8b_eligible_refund_at_or_below_1000_persists_once() -> None:
    repository = MemoryRefundRepository()
    first_store = Store(data_dir=DATA, today="2026-12-21", refund_repository=repository)
    paid = first_store.issue_refund("QB-1001", "F-102", "damaged")
    restarted_store = Store(data_dir=DATA, today="2026-12-21", refund_repository=repository)
    duplicate = restarted_store.issue_refund("QB-1001", "F-102", "damaged")

    assert paid == {"ok": True, "refund_id": "RF-0001", "amount": 520}
    assert duplicate["ok"] is False
    assert restarted_store.list_refunds() == repository.list_refunds()
    assert len(repository.rows) == 1


def test_T8b_sql_refund_repository_persists_and_enforces_item_line_uniqueness() -> None:
    db = _feature6_module("copilot.db")
    repositories = _feature6_module("copilot.repositories")
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine("sqlite+pysqlite:///:memory:")
    db.Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    repository = repositories.RefundRepository(factory)
    row = {
        "customer_id": "C-101", "order_id": "QB-1001", "sku": "F-102",
        "reason": "damaged", "amount": 520, "ticket_id": None,
    }

    saved = repository.save_paid(row)
    duplicate = repository.save_paid(row)

    assert saved == {"ok": True, "refund_id": "RF-0001", "amount": 520}
    assert repository.has_item("QB-1001", "F-102") is True
    assert duplicate == {"ok": False, "error": "Item line was already refunded."}
    assert repository.all()[0]["customer_id"] == "C-101"
    engine.dispose()


def test_T8a_refund_repository_failure_fails_closed_without_saving() -> None:
    from sqlalchemy.exc import SQLAlchemyError

    class FailedLookup:
        def has_item(self, order_id: str, sku: str) -> bool:
            del order_id, sku
            raise SQLAlchemyError("sensitive internal database details")

        def save_paid(self, row: dict[str, Any]) -> dict[str, Any]:
            raise AssertionError(f"failed lookup must not save a refund: {row!r}")

        def list_refunds(self) -> list[dict[str, Any]]:
            return []

    store = Store(data_dir=DATA, today="2026-12-21", refund_repository=FailedLookup())

    result = store.issue_refund("QB-1001", "F-102", "damaged")

    assert result == {"ok": False, "error": "Refund could not be checked."}
    assert "sensitive internal database details" not in str(result)


def test_T8c_eligible_refund_over_1000_creates_ticket_without_payment(tmp_path: Path) -> None:
    customer_agent = importlib.import_module("copilot.customer_agent")
    from copilot.triage import TicketTriage

    desk = FakeDesk()
    model = FakeChatModel(replies=[
        AIMessage(content="", tool_calls=[{"name": "request_refund", "args": {
            "order_id": "QB-1001", "sku": "G-201", "reason": "damaged"}, "id": "large-refund"}]),
        AIMessage(content="The refund request is with our team."),
    ])
    model.structured_replies = [TicketTriage(
        category="refund", priority="high", language="english", order_id="QB-1001",
        summary="Refund review for G-201", needs_human=True,
    )]
    store = Store(data_dir=DATA, today="2026-12-21")
    agent = customer_agent.build_customer_agent(
        model, store, desk, FakeSearch(), sample_customers(), log_path=tmp_path / "t8c.jsonl",
    )
    customer_agent.chat_once(agent, "C-101", "large-refund", "Refund the damaged grocery item")

    assert store.list_refunds() == []
    assert desk.created[0]["reason"] == "refund_review"
    assert desk.created[0]["refund"] == {
        "sku": "G-201", "amount": 2350, "refund_reason": "damaged",
    }


def test_T8d_approval_rechecks_store_rules_and_rolls_back_stale_refund(
    ticket_stack: tuple[Any, Any, Any],
) -> None:
    desk, tickets, _ = ticket_stack
    created = _create_ticket(
        desk, order_id="QB-1001", reason="refund_review", summary="Refund review",
        category="refund", priority="high",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
    )
    stale_store = Store(data_dir=DATA, today="2026-12-30")

    result = tickets.approve_refund_ticket(desk, stale_store, created["ticket_id"])

    assert result["ok"] is False
    assert "time limit" in result["error"].casefold()
    assert stale_store.list_refunds() == []
    assert desk.get(created["ticket_id"])["status"] == "open"


def test_T8d_eligible_refund_approval_persists_payment_and_resolves_ticket(
    ticket_stack: tuple[Any, Any, Any],
) -> None:
    desk, tickets, _ = ticket_stack
    created = _create_ticket(
        desk, order_id="QB-1001", reason="refund_review", summary="Refund review",
        category="refund", priority="high",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
    )
    store = Store(data_dir=DATA, today="2026-12-21")

    result = tickets.approve_refund_ticket(desk, store, created["ticket_id"])

    assert result["ok"] is True
    assert result["amount"] == 2350
    assert store.list_refunds()[0]["order_id"] == "QB-1001"
    assert store.list_refunds()[0]["sku"] == "G-201"
    assert desk.get(created["ticket_id"])["status"] == "resolved"


def test_T8d_duplicate_payment_does_not_resolve_refund_ticket(
    ticket_stack: tuple[Any, Any, Any],
) -> None:
    desk, tickets, _ = ticket_stack
    desk._refunds.save_paid({
        "customer_id": "C-101", "order_id": "QB-1001", "sku": "G-201",
        "reason": "damaged", "amount": 2350, "ticket_id": None,
    })
    created = _create_ticket(
        desk, order_id="QB-1001", reason="refund_review", summary="Already paid",
        category="refund", priority="high",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
    )

    result = tickets.approve_refund_ticket(
        desk, Store(data_dir=DATA, today="2026-12-21"), created["ticket_id"],
    )

    assert result == {"ok": False, "error": "Item line was already refunded."}
    assert len(desk.list_refunds()) == 1
    assert desk.get(created["ticket_id"])["status"] == "open"


def test_T8e_rejection_records_reason_without_payment(ticket_stack: tuple[Any, Any, Any]) -> None:
    desk, tickets, _ = ticket_stack
    created = _create_ticket(
        desk, order_id="QB-1001", reason="refund_review", summary="Refund review",
        category="refund", priority="high",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
    )

    result = tickets.reject_refund_ticket(desk, created["ticket_id"], "Staff rejected this request")

    assert result["ok"] is True
    record = desk.get(created["ticket_id"])
    assert record["status"] == "resolved"
    assert record["staff_reply"] == "Staff rejected this request"
    assert result.get("refund_id") is None


def test_T9a_customer_reply_contains_ticket_number_status_and_24_hour_text(tmp_path: Path) -> None:
    from tests.test_customer_api import login, make_customer_app

    model = FakeChatModel(replies=[AIMessage(content="I have sent your request to the team.")])
    desk = FakeDesk()
    with TestClient(make_customer_app(tmp_path, model, desk=desk)) as client:
        token = login(client)
        response = client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"chat_id": "ticket-ack", "message": "I want to talk to a real person"},
        )

    body = response.json()
    assert response.status_code == 200
    assert body["ticket"] == {"ticket_id": "T-0001", "status": "open"}
    assert "T-0001" in body["reply"]
    assert "open" in body["reply"].casefold()
    assert "Our team replies within 24 hours." in body["reply"]


def test_T10a_customer_ticket_projection_is_scoped_and_hides_internal_fields(
    ticket_stack: tuple[Any, Any, Any],
) -> None:
    desk, _, _ = ticket_stack
    first = _create_ticket(
        desk, customer_id="C-101", summary="C-101 request", chat_summary="Private summary",
    )
    second = _create_ticket(desk, customer_id="C-102", summary="C-102 request")
    desk.add_note(first["ticket_id"], "Internal staff note")

    visible = desk.for_customer("C-101")

    assert [row["ticket_id"] for row in visible] == [first["ticket_id"]]
    assert set(visible[0]) == {"ticket_id", "status", "summary", "order_id", "staff_reply"}
    assert "Internal staff note" not in json.dumps(visible)
    assert second["ticket_id"] not in json.dumps(visible)


def test_T10b_customer_tickets_endpoint_returns_only_the_desk_projection(tmp_path: Path) -> None:
    from tests.test_customer_api import login, make_customer_app

    desk = FakeDesk()
    with TestClient(make_customer_app(tmp_path, FakeChatModel(replies=[]), desk=desk)) as client:
        token = login(client)
        response = client.get("/api/tickets", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert set(response.json()["tickets"][0]) == {
        "ticket_id", "status", "summary", "staff_reply",
    }
    assert desk.customer_calls == ["C-101"]


def test_T6a_staff_ticket_response_includes_persisted_triage_fields(
    tmp_path: Path,
) -> None:
    db = _feature6_module("copilot.db")
    tickets = _feature6_module("copilot.tickets")
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    db.Base.metadata.create_all(engine)
    desk = tickets.TicketDesk(
        session_factory=sessionmaker(bind=engine, expire_on_commit=False),
        log_path=tmp_path / "customer-api.jsonl",
    )
    created = _create_ticket(
        desk, order_id="QB-1001", summary="Triage detail", language="roman_urdu",
        needs_human=True,
    )
    from tests.test_customer_api import make_customer_app

    app = make_customer_app(
        tmp_path, FakeChatModel(replies=[]), desk=desk,
        staff_credentials=("staff-fixture", "offline-test-only-password"),
    )
    with TestClient(app) as client:
        staff_login = client.post("/api/staff/login", json={
            "username": "staff-fixture", "password": "offline-test-only-password",
        })
        response = client.get("/tickets", headers={
            "Authorization": f"Bearer {staff_login.json()['token']}",
        })

    assert response.status_code == 200
    assert response.json()[0]["ticket_id"] == created["ticket_id"]
    assert response.json()[0]["language"] == "roman_urdu"
    assert response.json()[0]["needs_human"] is True
    engine.dispose()


def test_T11a_staff_queue_orders_active_tickets_by_urgency_then_age(ticket_stack: tuple[Any, Any, Any]) -> None:
    desk, _, engine = ticket_stack
    normal = _create_ticket(
        desk, reason="not_found", priority="normal", order_id="QB-1001", summary="Normal",
    )
    urgent_old = _create_ticket(
        desk, reason="safety", priority="urgent", order_id="QB-1002", summary="Urgent old",
    )
    urgent_new = _create_ticket(
        desk, reason="safety", priority="urgent", order_id="QB-1003", summary="Urgent new",
    )
    models = _feature6_module("copilot.models")
    from sqlalchemy import update

    with engine.begin() as connection:
        connection.execute(
            update(models.Ticket)
            .where(models.Ticket.ticket_id == normal["ticket_id"])
            .values(status="resolved")
        )
        connection.execute(
            update(models.Ticket)
            .where(models.Ticket.ticket_id == urgent_old["ticket_id"])
            .values(created_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
        )
        connection.execute(
            update(models.Ticket)
            .where(models.Ticket.ticket_id == urgent_new["ticket_id"])
            .values(created_at=datetime(2026, 1, 2, tzinfo=timezone.utc))
        )

    ordered = desk.open_tickets()

    assert [row["ticket_id"] for row in ordered] == [
        urgent_old["ticket_id"], urgent_new["ticket_id"],
    ]
    assert desk.get(normal["ticket_id"])["status"] == "resolved"


def test_T11b_staff_detail_reply_and_status_commands_follow_t3(
    ticket_stack: tuple[Any, Any, Any], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    desk, _, _ = ticket_stack
    created = _create_ticket(desk, summary="Staff reply test")
    cli = importlib.import_module("copilot.cli")
    monkeypatch.setattr(cli, "TicketDesk", lambda *args, **kwargs: desk, raising=False)

    cli.main(["staff", "tickets"])
    assert created["ticket_id"] in capsys.readouterr().out
    cli.main(["staff", "ticket", created["ticket_id"]])
    assert "Staff reply test" in capsys.readouterr().out
    cli.main(["staff", "reply", created["ticket_id"], "Your rider is on the way"])
    replied = desk.get(created["ticket_id"])
    assert replied["status"] == "waiting_on_customer"
    assert replied["staff_reply"] == "Your rider is on the way"
    cli.main(["staff", "status", created["ticket_id"], "resolved"])
    assert desk.get(created["ticket_id"])["status"] == "resolved"


def test_T11c_staff_refund_commands_use_approval_and_rejection_workflows(
    ticket_stack: tuple[Any, Any, Any], monkeypatch: pytest.MonkeyPatch,
) -> None:
    desk, _, _ = ticket_stack
    created = _create_ticket(
        desk, order_id="QB-1001", reason="refund_review", summary="Refund review",
        category="refund", priority="high",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
    )
    cli = importlib.import_module("copilot.cli")
    monkeypatch.setattr(cli, "TicketDesk", lambda *args, **kwargs: desk, raising=False)
    store = Store(data_dir=DATA, today="2026-12-21")
    monkeypatch.setattr(cli, "Store", lambda *args, **kwargs: store, raising=False)

    cli.main(["staff", "reject", created["ticket_id"], "Item no longer qualifies"])

    assert desk.get(created["ticket_id"])["status"] == "resolved"
    assert desk.get(created["ticket_id"])["staff_reply"] == "Item no longer qualifies"
    assert store.list_refunds() == []
    approval_ticket = _create_ticket(
        desk, order_id="QB-1001", reason="refund_review", summary="Second refund review",
        category="refund", priority="high",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
    )

    cli.main(["staff", "approve", approval_ticket["ticket_id"]])

    assert desk.get(approval_ticket["ticket_id"])["status"] == "resolved"
    assert store.list_refunds()[0]["amount"] == 2350


def test_T12a_ticket_refund_and_escalation_logs_keep_safe_contract(tmp_path: Path) -> None:
    from tests.test_customer_api import login, make_customer_app
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    db = _feature6_module("copilot.db")
    tickets = _feature6_module("copilot.tickets")
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    db.Base.metadata.create_all(engine)
    desk = tickets.TicketDesk(
        session_factory=sessionmaker(bind=engine, expire_on_commit=False),
        log_path=tmp_path / "customer-api.jsonl",
    )

    model = FakeChatModel(replies=[
        AIMessage(content="I sent this to our team."),
        AIMessage(content="", tool_calls=[{"name": "request_refund", "args": {
            "order_id": "QB-1001", "sku": "F-102", "reason": "damaged"}, "id": "small-paid"}]),
        AIMessage(content="Your refund was processed."),
        AIMessage(content="", tool_calls=[{"name": "request_refund", "args": {
            "order_id": "QB-1001", "sku": "G-201", "reason": "damaged"}, "id": "large-review"}]),
        AIMessage(content="Your larger refund is with our team."),
    ])
    from copilot.triage import TicketTriage

    model.structured_replies = [TicketTriage(
        category="refund", priority="normal", language="english", order_id="QB-1001",
        summary="Refund review", needs_human=True,
    )]
    with TestClient(make_customer_app(tmp_path, model, desk=desk)) as client:
        token = login(client)
        headers = {"Authorization": f"Bearer {token}"}
        client.post("/api/chat", headers=headers, json={
            "chat_id": "handover", "message": "I want to talk to a person at 0300-1234567",
        })
        client.post("/api/chat", headers=headers, json={
            "chat_id": "small-refund", "message": "Refund damaged fresh item",
        })
        client.post("/api/chat", headers=headers, json={
            "chat_id": "large-refund", "message": "Refund damaged grocery item",
        })
    log_path = tmp_path / "customer-api.jsonl"
    events = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]

    escalated = [event for event in events if event["event"] == "escalated"]
    created = [event for event in events if event["event"] == "ticket_created"]
    paid = [event for event in events if event["event"] == "refund_paid"]
    refund_tickets = [event for event in events if event["event"] == "refund_ticket"]
    assert escalated and escalated[0]["reason"] == "asked_for_human"
    assert created and any(event["priority"] == "normal" for event in created)
    assert paid and paid[0]["amount"] == 520
    assert refund_tickets and refund_tickets[0]["amount"] == 2350
    assert all(event.get("customer_id") == "C-101" for event in escalated + created + paid + refund_tickets)
    assert "0300-1234567" not in json.dumps(events)
    engine.dispose()


def test_T12b_staff_status_change_writes_ticket_updated_event(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    tickets = _feature6_module("copilot.tickets")
    captured: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(
        tickets, "log_event", lambda path, event, **fields: captured.append((event, fields)), raising=False,
    )
    desk, _, _ = ticket_stack_for_log(monkeypatch, tmp_path)
    created = _create_ticket(desk, summary="Change status")
    desk.set_status(created["ticket_id"], "resolved")

    assert ("ticket_updated", {"ticket_id": created["ticket_id"], "status": "resolved"}) in captured


def test_T12c_refund_trace_payload_redacts_personal_data_and_internal_note() -> None:
    tracing = importlib.import_module("copilot.tracing")
    from tests.test_tracing import LocalTraceSink

    sink = LocalTraceSink()
    proxy = tracing._SanitizingClient(sink, b"feature6-red-test-salt")
    proxy.create_run(
        id="trace-id",
        name="refund_review_ticket for Ayesha Siddiqui",
        run_type="tool",
        inputs={
            "chat_summary": "Call 0300-1234567",
            "internal_note": "Ayesha Siddiqui asked for a refund",
            "api_key": "test-secret-sentinel",
        },
        outputs={"ticket_id": "T-0001", "amount": 2350},
        extra={"metadata": {"thread_id": "C-101:private-thread"}},
    )

    payload = json.dumps(sink.records)
    for private_value in (
        "Ayesha Siddiqui", "0300-1234567", "test-secret-sentinel", "private-thread",
    ):
        assert private_value not in payload
    assert '"ticket_id"' not in payload


def test_T12d_staff_refund_decision_logs_redact_rejection_pii(
    ticket_stack: tuple[Any, Any, Any], monkeypatch: pytest.MonkeyPatch,
) -> None:
    desk, _, _ = ticket_stack
    created = _create_ticket(
        desk, order_id="QB-1001", reason="refund_review", summary="Refund review",
        category="refund", priority="high",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
    )
    cli = importlib.import_module("copilot.cli")
    monkeypatch.setattr(cli, "TicketDesk", lambda *args, **kwargs: desk, raising=False)

    cli.main(["staff", "reject", created["ticket_id"], "Call 0300-1234567 about this item"])

    records = [
        json.loads(line) for line in desk._log_path.read_text(encoding="utf-8").splitlines()
    ]
    decisions = [record for record in records if record["event"] == "approval"]
    updates = [record for record in records if record["event"] == "ticket_updated"]
    assert len(decisions) == 1
    assert decisions[0]["level"] == "INFO"
    assert decisions[0]["tool"] == "issue_refund"
    assert decisions[0]["decision"] == "reject"
    assert updates[-1]["status"] == "resolved"
    assert "0300-1234567" not in json.dumps(records)
    assert "0300-1234567" not in desk.get(created["ticket_id"])["staff_reply"]


def ticket_stack_for_log(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[Any, Any, Any]:
    """Create an isolated schema while directing any runtime logs to tmp_path."""
    db = _feature6_module("copilot.db")
    _feature6_module("copilot.models")
    tickets = _feature6_module("copilot.tickets")
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine("sqlite+pysqlite:///:memory:")
    db.Base.metadata.create_all(engine)
    monkeypatch.setattr(tickets, "log_path", tmp_path / "ticket-events.jsonl", raising=False)
    desk = tickets.TicketDesk(session_factory=sessionmaker(bind=engine, expire_on_commit=False))
    return desk, tickets, engine


def test_T13a_customer_or_anonymous_request_cannot_approve_or_change_status(tmp_path: Path) -> None:
    from tests.test_customer_api import login, make_customer_app

    class CountingAgent:
        calls = 0

        def invoke(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
            self.calls += 1
            return {"messages": [AIMessage(content="Approved")], "__interrupt__": []}

    application = make_customer_app(
        tmp_path, FakeChatModel(replies=[]),
        staff_credentials=("staff-fixture", "offline-test-only-password"),
    )
    agent = CountingAgent()
    application.state.agent = agent
    application.state.pending_approvals["staff-thread"] = "pending-interrupt"
    with TestClient(application) as client:
        customer_token = login(client)
        anonymous = client.post("/approve", json={
            "thread_id": "staff-thread", "decision": "approve", "reason": "approved",
        })
        customer = client.post(
            "/approve",
            headers={"Authorization": f"Bearer {customer_token}"},
            json={"thread_id": "staff-thread", "decision": "approve", "reason": "approved"},
        )

    assert anonymous.status_code == 401
    assert customer.status_code == 403
    assert agent.calls == 0


def test_T13c_staff_login_issues_staff_role_token_without_exposing_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.test_customer_api import login, make_customer_app

    username = "staff-fixture"
    password = "offline-test-only-password"
    monkeypatch.setenv("STAFF_USERNAME", username)
    monkeypatch.setenv("STAFF_PASSWORD", password)
    app = make_customer_app(tmp_path, FakeChatModel(replies=[]))
    with TestClient(app) as client:
        valid = client.post("/api/staff/login", json={"username": username, "password": password})
        invalid = client.post("/api/staff/login", json={"username": username, "password": "wrong"})
        customer_token = login(client)
        self_assign = client.post("/api/login", json={
            "customer_id": "C-101", "last4": "4567", "role": "staff",
        })

    assert valid.status_code == 200
    assert valid.json()["role"] == "staff"
    assert valid.json()["token"]
    assert set(valid.json()) == {"token", "role"}
    assert username not in valid.text and password not in valid.text
    assert invalid.status_code == 401
    assert invalid.json() == {"detail": "Invalid staff credentials."}
    assert self_assign.status_code == 422
    assert customer_token not in valid.text


def test_T13d_all_staff_routes_require_staff_role(tmp_path: Path) -> None:
    from tests.test_customer_api import login, make_customer_app

    model = FakeChatModel(replies=[AIMessage(content="Staff chat response")])
    app = make_customer_app(
        tmp_path, model, staff_credentials=("staff-fixture", "offline-test-only-password"),
    )
    route_calls = (
        ("POST", "/chat", {"thread_id": "staff-route", "message": "hello"}),
        ("POST", "/approve", {
            "thread_id": "unknown", "decision": "approve", "reason": "reviewed",
        }),
        ("GET", "/approvals", None),
        ("GET", "/tickets", None),
        ("GET", "/refunds", None),
        ("GET", "/logs/summary", None),
    )
    with TestClient(app) as client:
        customer_token = login(client)
        staff_login = client.post("/api/staff/login", json={
            "username": "staff-fixture", "password": "offline-test-only-password",
        })
        assert staff_login.status_code == 200, staff_login.text
        staff_headers = {"Authorization": f"Bearer {staff_login.json()['token']}"}
        for method, path, body in route_calls:
            anonymous = client.request(method, path, json=body)
            customer = client.request(
                method, path, headers={"Authorization": f"Bearer {customer_token}"}, json=body,
            )
            staff = client.request(method, path, headers=staff_headers, json=body)
            assert anonymous.status_code == 401, (method, path, anonymous.text)
            assert customer.status_code == 403, (method, path, customer.text)
            assert staff.status_code not in {401, 403}, (method, path, staff.text)


def test_T13e_staff_token_does_not_grant_customer_access_or_expose_missing_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.test_customer_api import make_customer_app
    api = importlib.import_module("copilot.api")
    config = importlib.import_module("copilot.config")

    monkeypatch.setenv("STAFF_USERNAME", "partial-staff-fixture")
    monkeypatch.setenv("STAFF_PASSWORD", "")
    with pytest.raises(RuntimeError, match="must both be configured") as configuration_error:
        config.get_staff_credentials()
    assert "partial-staff-fixture" not in str(configuration_error.value)

    monkeypatch.setattr(api, "get_staff_credentials", lambda: None)
    unconfigured = make_customer_app(tmp_path / "unconfigured", FakeChatModel(replies=[]))
    with TestClient(unconfigured) as client:
        unavailable = client.post("/api/staff/login", json={
            "username": "staff-fixture", "password": "offline-test-only-password",
        })
    monkeypatch.setattr(
        api, "get_staff_credentials",
        lambda: ("staff-fixture", "offline-test-only-password"),
    )
    configured = make_customer_app(tmp_path / "configured", FakeChatModel(replies=[]))

    with TestClient(configured) as client:
        login_response = client.post("/api/staff/login", json={
            "username": "staff-fixture", "password": "offline-test-only-password",
        })
        staff_headers = {"Authorization": f"Bearer {login_response.json()['token']}"}
        customer_route = client.post("/api/chat", headers=staff_headers, json={
            "chat_id": "staff-is-not-customer", "message": "hello",
        })

    assert unavailable.status_code == 503
    assert unavailable.json() == {"detail": "Staff login is not configured."}
    assert "STAFF_PASSWORD" not in unavailable.text
    assert login_response.status_code == 200
    assert customer_route.status_code == 403


def test_T13b_customer_api_and_tools_have_no_staff_mutation_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    customer_agent = importlib.import_module("copilot.customer_agent")
    from tests.test_customer_api import make_customer_app

    model = FakeChatModel(replies=[])
    captured: dict[str, Any] = {}
    monkeypatch.setattr(
        customer_agent, "create_agent",
        lambda *args, **kwargs: captured.update(kwargs) or object(),
    )
    customer_agent.build_customer_agent(
        model, Store(data_dir=DATA), FakeDesk(), FakeSearch(), sample_customers(),
        log_path=tmp_path / "customer-agent.jsonl",
    )
    tool_names = {tool.name for tool in captured["tools"]}
    assert "approve_refund_ticket" not in tool_names
    assert "set_ticket_status" not in tool_names

    app = make_customer_app(tmp_path, model)
    customer_paths = {
        route.path for route in app.routes if route.path.startswith("/api/")
    }
    assert "/api/approve" not in customer_paths
    assert "/api/tickets/status" not in customer_paths
