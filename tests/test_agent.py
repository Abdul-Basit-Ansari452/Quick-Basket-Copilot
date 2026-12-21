"""RED acceptance tests for Feature 2 support chat; all model replies are offline."""

import importlib
import json
import runpy
import shutil
import sys
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.types import Command

from copilot import config
from copilot.store import Store
from tests.fakes import FakeChatModel


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail loudly if a Feature 2 test attempts a network connection."""
    import socket

    def blocked(*_args, **_kwargs):
        raise AssertionError("Feature 2 tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)


def agent_module():
    return importlib.import_module("copilot.agent")


def fake_tool_reply(name: str, args: dict, number: int = 1) -> AIMessage:
    return AIMessage(content="", tool_calls=[{
        "name": name, "args": args, "id": f"call-{number}",
    }])


def make_store() -> Store:
    return Store(data_dir=DATA_DIR, today="2026-12-21")


def prepare_cli_cwd(monkeypatch, tmp_path: Path) -> None:
    shutil.copytree(DATA_DIR, tmp_path / "data")
    monkeypatch.chdir(tmp_path)


def invoke(agent, text: str, thread_id: str = "chat-1"):
    return agent.invoke(
        {"messages": [{"role": "user", "content": text}]},
        config={"configurable": {"thread_id": thread_id}},
    )


def events(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def run_cli(monkeypatch, capsys, args: list[str], inputs: list[str] | None = None) -> str:
    if inputs is not None:
        replies = iter(inputs)
        monkeypatch.setattr("builtins.input", lambda *_args: next(replies))
    monkeypatch.setattr(sys, "argv", ["copilot.cli", *args])
    runpy.run_module("copilot.cli", run_name="__main__")
    return capsys.readouterr().out


def test_R24a_exact_five_tools_delegate_to_same_store(tmp_path: Path) -> None:
    module = agent_module()
    assert module.TOOL_NAMES == [
        "get_order", "find_products", "check_refund", "issue_refund", "create_ticket",
    ]
    calls = [
        {"name": "get_order", "args": {"order_id": "QB-1001"}, "id": "call-1"},
        {"name": "find_products", "args": {"query": "milk"}, "id": "call-2"},
        {"name": "check_refund", "args": {
            "order_id": "QB-1001", "sku": "F-102", "reason": "damaged",
        }, "id": "call-3"},
        {"name": "create_ticket", "args": {
            "summary": "Need order help", "category": "order_status",
            "priority": "normal", "order_id": "QB-1001",
        }, "id": "call-4"},
    ]
    model = FakeChatModel(replies=[AIMessage(content="", tool_calls=calls), AIMessage(content="Done")])
    store = make_store()
    agent = module.build_agent(model, store, log_path=tmp_path / "agent.jsonl")
    result = invoke(agent, "Please check this order and make a ticket")
    outputs = {message.name: str(message.content) for message in result["messages"]
               if isinstance(message, ToolMessage)}
    assert set(outputs) == set(module.TOOL_NAMES) - {"issue_refund"}
    assert "QB-1001" in outputs["get_order"]
    assert "eligible" in outputs["check_refund"].lower()
    assert "T-0001" in outputs["create_ticket"]
    assert store.list_tickets()[0]["summary"] == "Need order help"


def test_R24b_refund_waits_for_approval_and_rejection_does_not_pay(tmp_path: Path) -> None:
    module = agent_module()
    args = {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"}
    store = make_store()
    model = FakeChatModel(replies=[fake_tool_reply("issue_refund", args), AIMessage(content="Understood")])
    agent = module.build_agent(model, store, log_path=tmp_path / "reject.jsonl")
    paused = invoke(agent, "Refund my damaged milk")
    assert paused.get("__interrupt__")
    assert store.list_refunds() == []
    agent.invoke(Command(resume={"decisions": [{"type": "reject", "message": "Staff declined"}]}),
                 config={"configurable": {"thread_id": "chat-1"}})
    assert store.list_refunds() == []

    approved_store = make_store()
    approved_model = FakeChatModel(replies=[
        fake_tool_reply("issue_refund", args), AIMessage(content="Refund issued"),
    ])
    approved_agent = module.build_agent(approved_model, approved_store,
                                        log_path=tmp_path / "approve.jsonl")
    assert invoke(approved_agent, "Refund my damaged milk").get("__interrupt__")
    assert approved_store.list_refunds() == []
    approved_agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}),
                          config={"configurable": {"thread_id": "chat-1"}})
    assert approved_store.list_refunds()[0]["refund_id"] == "RF-0001"


def test_R25a_prompt_contains_policies_and_tool_grounding(tmp_path: Path) -> None:
    model = FakeChatModel(replies=[AIMessage(content="Hello")])
    agent = agent_module().build_agent(model, make_store(), log_path=tmp_path / "agent.jsonl")
    invoke(agent, "When do you deliver?")
    prompt = "\n".join(str(message.content) for message in model.received_messages[0])
    assert "9:00 AM to 9:00 PM" in prompt
    assert "Rs 150" in prompt
    assert "tool" in prompt.lower() and "order" in prompt.lower()
    assert "check_refund" in prompt
    assert "promis" in prompt.lower()


def test_R25b_prompt_covers_language_scope_and_ticket(tmp_path: Path) -> None:
    model = FakeChatModel(replies=[AIMessage(content="Ji, madad karta hoon")])
    agent = agent_module().build_agent(model, make_store(), log_path=tmp_path / "agent.jsonl")
    result = invoke(agent, "Mera order kahan hai?")
    prompt = "\n".join(str(message.content) for message in model.received_messages[0]).lower()
    for phrase in ("english", "urdu", "roman urdu", "quickbasket", "ticket"):
        assert phrase in prompt
    assert result["messages"][-1].content == "Ji, madad karta hoon"


def test_R26a_same_thread_remembers_prior_turn(tmp_path: Path) -> None:
    model = FakeChatModel(replies=[AIMessage(content="First answer"), AIMessage(content="Second answer")])
    agent = agent_module().build_agent(model, make_store(), log_path=tmp_path / "agent.jsonl")
    invoke(agent, "My order is QB-1001", thread_id="same")
    invoke(agent, "What was my order?", thread_id="same")
    history = " ".join(str(message.content) for message in model.received_messages[-1])
    assert "My order is QB-1001" in history
    assert "First answer" in history


def test_R26b_new_thread_has_no_prior_messages(tmp_path: Path) -> None:
    model = FakeChatModel(replies=[AIMessage(content="First answer"), AIMessage(content="New chat")])
    agent = agent_module().build_agent(model, make_store(), log_path=tmp_path / "agent.jsonl")
    invoke(agent, "My order is QB-1001", thread_id="old")
    invoke(agent, "Hello", thread_id="new")
    history = " ".join(str(message.content) for message in model.received_messages[-1])
    assert "My order is QB-1001" not in history
    assert "First answer" not in history
    assert "Hello" in history


def test_R27a_cli_shows_tools_before_final_reply(monkeypatch, capsys, tmp_path: Path) -> None:
    model = FakeChatModel(replies=[
        fake_tool_reply("get_order", {"order_id": "QB-1001"}),
        AIMessage(content="Order found"),
    ])
    monkeypatch.setattr(config, "get_model", lambda: model)
    prepare_cli_cwd(monkeypatch, tmp_path)
    output = run_cli(monkeypatch, capsys, ["chat"], ["Check QB-1001", "exit"])
    assert "get_order" in output
    assert output.index("get_order") < output.index("Order found")


def test_R27b_cli_new_and_exit(monkeypatch, capsys, tmp_path: Path) -> None:
    model = FakeChatModel(replies=[AIMessage(content="First"), AIMessage(content="Second")])
    monkeypatch.setattr(config, "get_model", lambda: model)
    prepare_cli_cwd(monkeypatch, tmp_path)
    output = run_cli(monkeypatch, capsys, ["chat"], ["First chat", "new", "Second chat", "exit"])
    assert "First" in output and "Second" in output
    assert len(model.received_messages) == 2
    second_history = " ".join(str(message.content) for message in model.received_messages[1])
    assert "First chat" not in second_history
    assert "Second chat" in second_history


def test_R24b_cli_rejection_does_not_execute_refund(monkeypatch, capsys, tmp_path: Path) -> None:
    model = FakeChatModel(replies=[
        fake_tool_reply("issue_refund", {
            "order_id": "QB-1001", "sku": "F-102", "reason": "damaged",
        }),
        AIMessage(content="Sorry, I cannot pay that refund without approval."),
    ])
    monkeypatch.setattr(config, "get_model", lambda: model)
    prepare_cli_cwd(monkeypatch, tmp_path)
    output = run_cli(
        monkeypatch, capsys, ["chat"],
        ["Refund damaged milk", "reject", "Staff declined", "exit"],
    )
    assert "Approval required" in output
    assert "issue_refund" in output
    assert "cannot pay" in output
    records = events(tmp_path / "logs" / "copilot.jsonl")
    assert any(record["event"] == "approval" and record["decision"] == "reject"
               for record in records)
    assert not any(record["event"] == "tool_call" and record["tool"] == "issue_refund"
                   for record in records)


def test_R24b_cli_approval_executes_eligible_refund(monkeypatch, capsys, tmp_path: Path) -> None:
    model = FakeChatModel(replies=[
        fake_tool_reply("issue_refund", {
            "order_id": "QB-1001", "sku": "F-102", "reason": "damaged",
        }),
        AIMessage(content="Your approved refund is being processed."),
    ])
    monkeypatch.setattr(config, "get_model", lambda: model)
    prepare_cli_cwd(monkeypatch, tmp_path)
    output = run_cli(
        monkeypatch, capsys, ["chat"],
        ["Refund damaged milk", "approve", "Verified by staff", "exit"],
    )
    assert "approved refund" in output
    model_history = " ".join(str(message.content) for message in model.received_messages[-1])
    assert "RF-0001" in model_history
    records = events(tmp_path / "logs" / "copilot.jsonl")
    assert any(record["event"] == "approval" and record["decision"] == "approve"
               and record["reason"] == "Verified by staff" for record in records)
    assert any(record["event"] == "tool_call" and record["tool"] == "issue_refund"
               and record["ok"] is True for record in records)
    assert sum(record["event"] == "message_in" for record in records) == 1
    assert sum(record["event"] == "message_out" for record in records) == 1
    assert sum(record["event"] == "approval" for record in records) == 1


def test_R28a_tool_exception_recovers_and_logs_safely(tmp_path: Path) -> None:
    class BrokenStore(Store):
        def get_order(self, order_id: str):
            raise RuntimeError("private 0300-1234567 dummy-secret-for-test")

    model = FakeChatModel(replies=[
        fake_tool_reply("get_order", {"order_id": "QB-1001"}),
        AIMessage(content="Sorry, I could not check that. I can create a ticket."),
    ])
    path = tmp_path / "agent.jsonl"
    agent = agent_module().build_agent(model, BrokenStore(DATA_DIR, "2026-12-21"), log_path=path)
    result = invoke(agent, "Check QB-1001")
    reply = str(result["messages"][-1].content)
    assert "sorry" in reply.lower() and "ticket" in reply.lower()
    assert "dummy-secret-for-test" not in reply + path.read_text(encoding="utf-8")
    assert "0300-1234567" not in reply + path.read_text(encoding="utf-8")
    assert any(item["event"] == "tool_call" and item["ok"] is False for item in events(path))
    assert any(item["event"] == "error" and item["level"] == "ERROR" for item in events(path))


def test_R29a_agent_uses_passed_fake_and_cli_uses_config(monkeypatch, capsys, tmp_path: Path) -> None:
    first = FakeChatModel(replies=[AIMessage(content="Offline agent")])
    agent = agent_module().build_agent(first, make_store(), log_path=tmp_path / "agent.jsonl")
    assert invoke(agent, "Hello")["messages"][-1].content == "Offline agent"
    assert len(first.received_messages) == 1
    second = FakeChatModel(replies=[AIMessage(content="Offline CLI")])
    calls = []

    def configured_model():
        calls.append(True)
        return second

    monkeypatch.setattr(config, "get_model", configured_model)
    prepare_cli_cwd(monkeypatch, tmp_path)
    output = run_cli(monkeypatch, capsys, ["chat"], ["Hello", "exit"])
    assert calls == [True]
    assert "Offline CLI" in output


def test_L5a_tool_logs_masked_args_status_and_duration(tmp_path: Path) -> None:
    model = FakeChatModel(replies=[
        fake_tool_reply("create_ticket", {
            "summary": "Call 0300-1234567", "category": "other", "priority": "normal",
        }),
        AIMessage(content="Ticket made"),
    ])
    path = tmp_path / "agent.jsonl"
    invoke(agent_module().build_agent(model, make_store(), log_path=path), "Please make a ticket")
    call = next(item for item in events(path) if item["event"] == "tool_call")
    assert call["tool"] == "create_ticket"
    assert call["args"]["summary"] == "Call [PHONE]"
    assert call["ok"] is True
    assert isinstance(call["ms"], (int, float)) and call["ms"] >= 0


def test_L6a_approval_logs_decision_and_masked_reason(tmp_path: Path) -> None:
    args = {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"}
    path = tmp_path / "agent.jsonl"
    model = FakeChatModel(replies=[fake_tool_reply("issue_refund", args), AIMessage(content="Okay")])
    agent = agent_module().build_agent(model, make_store(), log_path=path)
    assert invoke(agent, "Please refund").get("__interrupt__")
    agent.invoke(Command(resume={"decisions": [{
        "type": "reject", "message": "Call 0300-1234567 first",
    }]}), config={"configurable": {"thread_id": "chat-1"}})
    approval = next(item for item in events(path) if item["event"] == "approval")
    assert approval["tool"] == "issue_refund"
    assert approval["decision"] == "reject"
    assert approval["reason"] == "Call [PHONE] first"
    assert approval["thread_id"] == "chat-1"
