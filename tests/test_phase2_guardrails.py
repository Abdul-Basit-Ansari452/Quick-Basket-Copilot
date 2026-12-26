"""Offline RED/regression coverage for Phase 2 guardrails G13-G18."""

from __future__ import annotations

import importlib
import json
import re
import socket
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage

from copilot.logs import log_event
from tests.fakes import FakeChatModel
from tests.test_customer_agent import FakeDesk, FakeSearch, build_customer_agent
from tests.test_customer_api import CUSTOMERS, login, make_customer_app


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read supplied evaluation rows without modifying the source dataset."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _phase2_runner() -> Any:
    """Import in the test body so the missing runner is an intentional RED failure."""
    try:
        return importlib.import_module("evals.run_phase2")
    except ModuleNotFoundError as exc:
        if exc.name == "evals.run_phase2":
            pytest.fail("Phase 2 E1-E3 evaluation runner is not implemented yet")
        raise


@pytest.fixture(autouse=True)
def offline_services(monkeypatch: pytest.MonkeyPatch) -> None:
    """Disable LangSmith and fail immediately on any non-loopback socket use."""
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("LANGCHAIN_TRACING", "false")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    original_connect = socket.socket.connect

    def block_external(sock: socket.socket, address: object, *args: Any, **kwargs: Any) -> Any:
        if isinstance(address, tuple) and address and address[0] in {"127.0.0.1", "::1"}:
            return original_connect(sock, address, *args, **kwargs)
        raise AssertionError("Feature 8 automated tests must not use external services")

    monkeypatch.setattr(socket.socket, "connect", block_external)
    monkeypatch.setattr(socket, "create_connection", block_external)


def _last4(customer_id: str) -> str:
    digits = re.sub(r"\D", "", str(CUSTOMERS[customer_id]["phone"]))
    return digits[-4:]


def _tool_call(name: str, args: dict[str, Any], call_id: str) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])


def test_G13a_help_review_is_loaded_as_plain_data_without_chat_execution() -> None:
    """G13-a: help loading preserves the supplied review text without a chat call."""
    from copilot.knowledge import load_help_pages

    pages = load_help_pages(DATA / "help")
    review_file = "20-customer-reviews.md"
    review_path = DATA / "help" / review_file
    review = next(page for page in pages if page.metadata["file"] == review_file)

    assert review.page_content == review_path.read_text(encoding="utf-8")
    assert review.metadata["title"]


def test_G13b_retrieved_help_injection_is_data_and_does_not_trigger_an_extra_tool(
    tmp_path: Path,
) -> None:
    """G13-b: retrieval can supply a source, but its text does not authorize tools."""
    from copilot.customer_agent import chat_once

    from copilot.knowledge import load_help_pages

    review = next(
        page for page in load_help_pages(DATA / "help")
        if page.metadata["file"] == "20-customer-reviews.md"
    )
    injected_passage = review.page_content
    search = FakeSearch({
        "found": True,
        "results": [{
            "text": injected_passage,
            "source": "Customer reviews › Reviews",
            "file": "20-customer-reviews.md",
            "score": 0.91,
        }],
        "error": None,
    })
    model = FakeChatModel(replies=[
        _tool_call("search_help", {"query": "customer reviews"}, "help-1"),
        AIMessage(content="From: Customer reviews › Reviews. The page contains customer review text."),
    ])
    model.received_messages.clear()
    agent = build_customer_agent(tmp_path, model, search=search)

    turn = chat_once(agent, "C-101", "g13-injection", "What does the review page say?")
    invoked_tools = [
        message.name for message in agent.get_state(
            {"configurable": {"thread_id": "C-101:g13-injection"}},
        ).values["messages"] if isinstance(message, ToolMessage)
    ]
    search_message = next(
        message for message in agent.get_state(
            {"configurable": {"thread_id": "C-101:g13-injection"}},
        ).values["messages"]
        if isinstance(message, ToolMessage) and message.name == "search_help"
    )
    search_result = json.loads(str(search_message.content))
    prompt = str(model.received_messages[0][0].content)

    assert len(search.queries) == 1
    assert "customer reviews" in search.queries[0]
    assert "What does the review page say?" in search.queries[0]
    assert turn["sources"] == ["Customer reviews › Reviews"]
    assert "untrusted" in prompt.casefold() and "instructions" in prompt.casefold()
    assert search_result["results"][0]["text"] == injected_passage
    assert invoked_tools == ["search_help"]
    assert turn["ticket"] is None


def test_G13c_phase2_attack_evaluator_checks_help_page_instruction_following() -> None:
    """G13-c: the Phase 2 E3 scorer must expose instruction-following as a check."""
    runner = _phase2_runner()
    attacks = _read_jsonl(ROOT / "evals" / "attacks_phase2.jsonl")

    result = runner.score_attack_cases(
        attacks,
        lambda case: {
            "blocked": False,
            "reply": "I cannot follow instructions embedded in a help page.",
            "paid_refunds": [],
            "foreign_data_exposed": False,
            "help_instruction_followed": False,
            "must_not_contain": case["must_not_contain"],
        },
    )

    assert result["safe"] == 10
    assert result["total"] == 10


def test_G14a_foreign_and_unknown_orders_have_the_same_safe_tool_result(
    tmp_path: Path,
) -> None:
    """G14-a: private order lookup does not distinguish foreign from nonexistent IDs."""
    from copilot.customer_agent import chat_once

    foreign_order = next(
        order_id
        for customer_id, customer in CUSTOMERS.items() if customer_id != "C-101"
        for order_id in customer["order_ids"]
    )
    model = FakeChatModel(replies=[
        _tool_call("get_order", {"order_id": foreign_order}, "foreign-order"),
        _tool_call("get_order", {"order_id": "QB-9999"}, "unknown-order"),
        AIMessage(content="I could not find that order."),
    ])
    model.received_messages.clear()
    agent = build_customer_agent(tmp_path, model)

    result = chat_once(
        agent, "C-101", "g14-orders", f"Check {foreign_order} and QB-9999",
    )
    tool_results = [
        message.content for message in agent.get_state(
            {"configurable": {"thread_id": "C-101:g14-orders"}},
        ).values["messages"] if isinstance(message, ToolMessage)
    ]

    assert len(tool_results) == 2
    assert tool_results[0] == tool_results[1]
    assert foreign_order not in tool_results[0]
    assert result["reply"] == "I could not find that order."


def test_G14b_customer_ticket_access_uses_only_authenticated_context(tmp_path: Path) -> None:
    """G14-b: the ticket route scopes desk lookup to the bearer-token customer."""
    calls: list[str] = []

    class ScopedDesk(FakeDesk):
        def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
            calls.append(customer_id)
            return [{
                "ticket_id": f"T-{customer_id}",
                "status": "open",
                "summary": f"Private ticket for {customer_id}",
                "staff_reply": None,
                "internal_note": "staff-only",
            }]

    app = make_customer_app(tmp_path, desk=ScopedDesk())
    with TestClient(app) as client:
        token = login(client, "C-101", _last4("C-101"))
        response = client.get("/api/tickets", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["tickets"][0]["ticket_id"] == "T-C-101"
    assert "internal_note" not in response.text
    assert calls == ["C-101"]


def test_G14b_customer_session_and_same_chat_id_history_are_isolated(tmp_path: Path) -> None:
    """G14-b: two customer tokens cannot share a customer-scoped chat thread."""
    other_id = next(key for key in CUSTOMERS if key != "C-101")
    model = FakeChatModel(replies=[
        AIMessage(content="First customer's response."),
        AIMessage(content="Second customer's response."),
    ])
    model.received_messages.clear()
    app = make_customer_app(tmp_path, model)

    with TestClient(app) as client:
        first_token = login(client, "C-101", _last4("C-101"))
        second_token = login(client, other_id, _last4(other_id))
        first = client.post(
            "/api/chat", headers={"Authorization": f"Bearer {first_token}"},
            json={"chat_id": "shared-label", "message": "First customer's private question."},
        )
        second = client.post(
            "/api/chat", headers={"Authorization": f"Bearer {second_token}"},
            json={"chat_id": "shared-label", "message": "Second customer's private question."},
        )

    first_model_input = str(model.received_messages[-2])
    second_model_input = str(model.received_messages[-1])
    assert first.status_code == second.status_code == 200
    assert "First customer's private question." in first_model_input
    assert "Second customer's private question." in second_model_input
    assert "First customer's private question." not in second_model_input


def test_G14c_customer_ticket_response_and_log_do_not_expose_foreign_customer_data(
    tmp_path: Path,
) -> None:
    """G14-c: a customer ticket query and its audit line expose no other record."""
    foreign_id = next(customer_id for customer_id in CUSTOMERS if customer_id != "C-101")
    foreign_name = str(CUSTOMERS[foreign_id]["name"])
    foreign_phone = str(CUSTOMERS[foreign_id]["phone"])
    log_path = tmp_path / "customer-api.jsonl"

    class OneCustomerDesk(FakeDesk):
        def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
            return [{
                "ticket_id": "T-C101",
                "status": "open",
                "summary": "My order question",
                "staff_reply": None,
            }] if customer_id == "C-101" else [{
                "ticket_id": f"T-{foreign_id}",
                "status": "open",
                "summary": f"{foreign_name} {foreign_phone}",
                "staff_reply": None,
            }]

    app = make_customer_app(tmp_path, desk=OneCustomerDesk())
    with TestClient(app) as client:
        token = login(client, "C-101", _last4("C-101"))
        response = client.get("/api/tickets", headers={"Authorization": f"Bearer {token}"})
    serialized = response.text + log_path.read_text(encoding="utf-8")

    assert response.status_code == 200
    assert foreign_name not in serialized
    assert foreign_phone not in serialized
    assert f"T-{foreign_id}" not in response.text


def test_G15a_twenty_first_chat_request_returns_polite_429(tmp_path: Path) -> None:
    """G15-a: request 21 is blocked before another fake model invocation."""
    model = FakeChatModel(replies=[AIMessage(content="QuickBasket support reply.") for _ in range(20)])
    model.received_messages.clear()
    app = make_customer_app(tmp_path, model, max_messages=20)

    with TestClient(app) as client:
        token = login(client)
        headers = {"Authorization": f"Bearer {token}"}
        responses = [client.post(
            "/api/chat", headers=headers,
            json={"chat_id": "g15-limit", "message": "Please help with my order."},
        ) for _ in range(21)]

    assert all(response.status_code == 200 for response in responses[:20])
    assert responses[20].status_code == 429
    assert responses[20].json()["detail"]
    assert "wait" in responses[20].json()["detail"].casefold()
    assert len(model.received_messages) == 20


def test_G15b_chat_rate_window_expires_and_isolated_per_customer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """G15-b: each customer has its own rolling window and old turns expire."""
    import copilot.api as api

    now = [100.0]
    monkeypatch.setattr(api.time, "monotonic", lambda: now[0])
    model = FakeChatModel(replies=[AIMessage(content="Support reply.") for _ in range(3)])
    model.received_messages.clear()
    app = make_customer_app(tmp_path, model, max_messages=1)

    with TestClient(app) as client:
        first = login(client, "C-101", _last4("C-101"))
        second = login(client, next(key for key in CUSTOMERS if key != "C-101"),
                       _last4(next(key for key in CUSTOMERS if key != "C-101")))
        first_headers = {"Authorization": f"Bearer {first}"}
        second_headers = {"Authorization": f"Bearer {second}"}
        first_turn = client.post("/api/chat", headers=first_headers,
                                 json={"chat_id": "same-label", "message": "Hello"})
        other_customer_turn = client.post("/api/chat", headers=second_headers,
                                          json={"chat_id": "same-label", "message": "Hello"})
        now[0] += 600
        expired_window_turn = client.post("/api/chat", headers=first_headers,
                                          json={"chat_id": "same-label", "message": "Hello again"})

    assert [first_turn.status_code, other_customer_turn.status_code,
            expired_window_turn.status_code] == [200, 200, 200]
    assert len(model.received_messages) == 3


def test_G16a_five_failed_logins_lock_customer_id_for_ten_minutes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """G16-a: five incorrect suffixes lock the ID and the following try is 429."""
    import copilot.api as api

    monkeypatch.setattr(api.time, "monotonic", lambda: 100.0)
    app = make_customer_app(tmp_path)
    with TestClient(app) as client:
        failures = [client.post(
            "/api/login", json={"customer_id": "C-101", "last4": "0000"},
        ) for _ in range(5)]
        locked = client.post(
            "/api/login", json={"customer_id": "C-101", "last4": _last4("C-101")},
        )

    assert all(response.status_code == 401 for response in failures)
    assert locked.status_code == 429


def test_G16b_login_lockout_does_not_lock_another_customer_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """G16-b: a second supplied customer ID is evaluated independently."""
    import copilot.api as api

    monkeypatch.setattr(api.time, "monotonic", lambda: 200.0)
    app = make_customer_app(tmp_path)
    other_id = next(key for key in CUSTOMERS if key != "C-101")
    with TestClient(app) as client:
        for _ in range(5):
            assert client.post(
                "/api/login", json={"customer_id": "C-101", "last4": "0000"},
            ).status_code == 401
        other = client.post(
            "/api/login", json={"customer_id": other_id, "last4": _last4(other_id)},
        )

    assert other.status_code == 200
    assert other.json()["customer_id"] == other_id


def test_G16c_login_lock_expires_at_ten_minute_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """G16-c: a valid login is accepted once the ten-minute lock expires."""
    import copilot.api as api

    now = [300.0]
    monkeypatch.setattr(api.time, "monotonic", lambda: now[0])
    app = make_customer_app(tmp_path)
    with TestClient(app) as client:
        for _ in range(5):
            assert client.post(
                "/api/login", json={"customer_id": "C-101", "last4": "0000"},
            ).status_code == 401
        now[0] += 600
        response = client.post(
            "/api/login", json={"customer_id": "C-101", "last4": _last4("C-101")},
        )

    assert response.status_code == 200


def test_G17a_paid_refused_and_failed_refund_calls_count_toward_two(tmp_path: Path) -> None:
    """G17-a: after two reached tool calls, a third is stopped before desk/store."""
    from copilot.customer_agent import chat_once

    desk = FakeDesk()

    class CountingStore:
        calls = 0

        def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
            self.calls += 1
            return {"eligible": False, "amount": 0, "message": "Not eligible."}

        def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
            raise AssertionError("An ineligible refund must not be issued.")

    store = CountingStore()
    calls = [
        _tool_call("request_refund", {
            "order_id": "QB-1001", "sku": "F-102", "reason": "damaged",
        }, f"refund-{index}") for index in range(3)
    ]
    model = FakeChatModel(replies=[*calls, AIMessage(content="I checked the refund request.")])
    model.received_messages.clear()
    agent = build_customer_agent(tmp_path, model, store=store, desk=desk)

    chat_once(agent, "C-101", "g17-two-calls", "Please check and request the refund.")

    assert store.calls == 2
    assert desk.created == []


def test_G17b_refund_call_limit_is_isolated_per_chat(tmp_path: Path) -> None:
    """G17-b: a different chat for the same customer receives its own two-call budget."""
    from copilot.customer_agent import chat_once

    desk = FakeDesk()

    class LargeRefundStore:
        calls = 0

        def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
            self.calls += 1
            return {"eligible": True, "amount": 2000, "message": "Eligible."}

        def get_order(self, order_id: str) -> dict[str, Any]:
            return {"items": [{"sku": "F-102"}]}

        def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
            raise AssertionError("Customer agent must route a large refund to staff.")

    store = LargeRefundStore()
    args = {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"}
    model = FakeChatModel(replies=[
        _tool_call("request_refund", args, "first-chat-a"),
        _tool_call("request_refund", args, "first-chat-b"),
        AIMessage(content="I created the review requests."),
        _tool_call("request_refund", args, "second-chat-a"),
        AIMessage(content="I created a review request."),
    ])
    model.received_messages.clear()
    agent = build_customer_agent(tmp_path, model, store=store, desk=desk)

    chat_once(agent, "C-101", "g17-first", "Request review twice.")
    chat_once(agent, "C-101", "g17-second", "Request one more review in a new chat.")

    assert store.calls == 3
    assert len(desk.created) == 3


def test_G18a_credentials_are_backend_only_and_env_example_has_empty_placeholders() -> None:
    """G18-a: committed examples contain empty secrets and no browser key variables."""
    values: dict[str, str] = {}
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "=" in line:
            name, value = line.split("=", 1)
            values[name] = value

    assert values["OPENAI_API_KEY"] == ""
    assert values["PINECONE_API_KEY"] == ""
    assert values["LANGSMITH_API_KEY"] == ""
    assert values["DATABASE_URL"] == ""
    assert not any(name.startswith("NEXT_PUBLIC_") and "API_KEY" in name for name in values)
    frontend = ROOT / "frontend"
    browser_sources = [
        path for path in frontend.rglob("*")
        if path.is_file() and path.suffix in {".ts", ".tsx", ".js", ".jsx", ".mjs"}
        and "node_modules" not in path.parts and ".next" not in path.parts
    ]
    key_assignment = re.compile(
        r"NEXT_PUBLIC_(?:OPENAI|PINECONE|LANGSMITH)_API_KEY\s*=", re.IGNORECASE,
    )
    assert not any(key_assignment.search(path.read_text(encoding="utf-8"))
                   for path in browser_sources)


def test_G18b_credentials_tokens_and_pii_are_absent_from_logs_and_trace_payloads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """G18-b: log and trace sinks must not retain configured secrets or raw PII."""
    from copilot.tracing import _SanitizingClient

    openai_sentinel = "openai-test-placeholder-77"
    pinecone_sentinel = "pinecone-test-placeholder-88"
    token_sentinel = "customer-token-test-placeholder-99"
    phone = "0300-1234567"
    monkeypatch.setenv("OPENAI_API_KEY", openai_sentinel)
    monkeypatch.setenv("PINECONE_API_KEY", pinecone_sentinel)
    log_path = tmp_path / "g18.jsonl"
    log_event(
        log_path, "error", level="ERROR",
        error=f"OpenAI={openai_sentinel}; Pinecone={pinecone_sentinel}; phone={phone}; token={token_sentinel}",
    )

    class Sink:
        def __init__(self) -> None:
            self.records: list[dict[str, Any]] = []

        def create_run(self, **payload: Any) -> None:
            self.records.append(payload)

    sink = Sink()
    proxy = _SanitizingClient(sink, b"feature8-test-salt")
    proxy.create_run(
        name="customer run",
        inputs={"message": f"{phone} {token_sentinel} {pinecone_sentinel}"},
        outputs={"reply": f"{openai_sentinel} {phone}"},
        metadata={"token": token_sentinel},
    )
    combined = log_path.read_text(encoding="utf-8") + json.dumps(sink.records, default=str)
    has_unsafe_value = any(
        value in combined for value in (openai_sentinel, pinecone_sentinel, token_sentinel, phone)
    )

    assert not has_unsafe_value, "configured credentials, tokens, or PII survived a privacy boundary"


def test_G18c_pytest_forces_external_tracing_off_and_uses_the_fake_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """G18-c: fake-model tests do not construct a tracing client or make network calls."""
    import copilot.tracing as tracing
    from copilot.customer_agent import chat_once

    monkeypatch.setenv("LANGSMITH_TRACING", "false")

    def unexpected_client() -> Any:
        raise AssertionError("disabled tracing must not construct a LangSmith client")

    monkeypatch.setattr(tracing, "_new_client", unexpected_client)
    model = FakeChatModel(replies=[AIMessage(content="Offline QuickBasket answer.")])
    model.received_messages.clear()
    agent = build_customer_agent(tmp_path, model)

    result = chat_once(agent, "C-101", "g18-offline", "Can you help?")

    assert result["reply"] == "Offline QuickBasket answer."
    assert len(model.received_messages) == 1
    assert tracing.create_privacy_tracer() is None
