"""RED acceptance tests for Feature 2 JSONL logs and log commands."""

import importlib
import json
import runpy
import socket
import sys
from datetime import datetime
from pathlib import Path

import pytest

from copilot.store import Store
from tests.fakes import FakeChatModel


COUNTERS = {
    "messages_in", "messages_out", "tool_calls", "tool_errors", "blocked",
    "refunds_approved", "refunds_rejected", "errors",
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*_args, **_kwargs):
        raise AssertionError("Feature 2 tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)


def logs_module():
    return importlib.import_module("copilot.logs")


def read_events(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def run_logs_cli(monkeypatch, capsys, args: list[str]) -> str:
    monkeypatch.setattr(sys, "argv", ["copilot.cli", "logs", *args])
    runpy.run_module("copilot.cli", run_name="__main__")
    return capsys.readouterr().out


def test_L1a_appends_jsonl_and_creates_parent(tmp_path: Path) -> None:
    logs = logs_module()
    path = tmp_path / "nested" / "copilot.jsonl"
    first = logs.log_event(path, "message_in", thread_id="chat-1", text="Hello", chars=5)
    second = logs.log_event(path, "message_out", thread_id="chat-1", text="Hi")
    assert path.is_file()
    assert read_events(path) == [first, second]
    assert len(path.read_text(encoding="utf-8").splitlines()) == 2


def test_L2a_chat_event_has_iso_time_level_event_thread(tmp_path: Path) -> None:
    record = logs_module().log_event(tmp_path / "copilot.jsonl", "message_in",
                                     thread_id="chat-1", text="Hello", chars=5)
    assert datetime.fromisoformat(record["time"])
    assert record["level"] == "INFO"
    assert record["event"] == "message_in"
    assert record["thread_id"] == "chat-1"


def test_L3a_feature_two_event_names_and_levels(tmp_path: Path) -> None:
    from langchain_core.messages import AIMessage

    agent_module = importlib.import_module("copilot.agent")
    model = FakeChatModel(replies=[
        AIMessage(content="", tool_calls=[{
            "name": "get_order", "args": {"order_id": "QB-1001"}, "id": "call-1",
        }]),
        AIMessage(content="Found it"),
    ])
    path = tmp_path / "copilot.jsonl"
    store = Store(Path(__file__).resolve().parents[1] / "data", "2026-12-21")
    agent = agent_module.build_agent(model, store, log_path=path)
    agent.invoke({"messages": [{"role": "user", "content": "Check QB-1001"}]},
                 config={"configurable": {"thread_id": "chat-1"}})
    by_event = {event["event"]: event for event in read_events(path)}
    for name in ("message_in", "message_out", "tool_call"):
        assert by_event[name]["level"] == "INFO"
        assert by_event[name]["thread_id"] == "chat-1"
    assert by_event["message_in"]["chars"] == len("Check QB-1001")


def test_L3b_later_guardrail_events_use_warning_schema(tmp_path: Path) -> None:
    logs = logs_module()
    path = tmp_path / "copilot.jsonl"
    for name in ("guardrail_blocked", "prompt_leak_blocked", "chat_flagged"):
        logs.log_event(path, name, level="WARNING", thread_id="chat-1")
    assert [(event["event"], event["level"]) for event in read_events(path)] == [
        ("guardrail_blocked", "WARNING"),
        ("prompt_leak_blocked", "WARNING"),
        ("chat_flagged", "WARNING"),
    ]


def test_L4a_masks_nested_pii_before_message_truncation(tmp_path: Path) -> None:
    logs = logs_module()
    path = tmp_path / "copilot.jsonl"
    text = "x" * 490 + " 0300-1234567 name@example.com 12345-1234567-1 1234 5678 9012 3456"
    record = logs.log_event(path, "message_in", thread_id="chat-1", text=text,
                            chars=len(text), args={"items": [
                                "0300-1234567", {"email": "name@example.com",
                                                  "cnic": "12345-1234567-1",
                                                  "card": "1234 5678 9012 3456"},
                            ]})
    serialized = path.read_text(encoding="utf-8")
    assert len(record["text"]) <= 500
    assert record["chars"] == len(text)
    assert record["args"]["items"][0] == "[PHONE]"
    for label in ("[PHONE]", "[EMAIL]", "[CNIC]", "[CARD]"):
        assert label in serialized
    for raw in ("0300-1234567", "name@example.com", "12345-1234567-1",
                "1234 5678 9012 3456"):
        assert raw not in serialized


def test_L4a_masks_personal_data_in_nested_field_names(tmp_path: Path) -> None:
    path = tmp_path / "copilot.jsonl"
    logs_module().log_event(
        path, "tool_call", thread_id="chat-1", tool="create_ticket",
        args={"Call 0300-1234567": "requested"}, ok=True, ms=1,
    )
    written = path.read_text(encoding="utf-8")
    assert "0300-1234567" not in written
    assert read_events(path)[0]["args"]["Call [PHONE]"] == "requested"


def test_L4b_never_logs_api_key(tmp_path: Path, monkeypatch) -> None:
    key = "dummy-secret-for-test"
    monkeypatch.setenv("OPENAI_API_KEY", key)
    path = tmp_path / "copilot.jsonl"
    record = logs_module().log_event(path, "error", level="ERROR", thread_id="chat-1",
                                     error=f"Request failed with {key}",
                                     args={"api_key": key, "OPENAI_API_KEY": key})
    assert key not in json.dumps(record)
    assert key not in path.read_text(encoding="utf-8")


def test_L7a_summary_counts_exact_eight_fields(tmp_path: Path) -> None:
    logs = logs_module()
    path = tmp_path / "copilot.jsonl"
    entries = [
        ("message_in", {}), ("message_out", {}),
        ("tool_call", {"tool": "get_order", "ok": True}),
        ("tool_call", {"tool": "find_products", "ok": False}),
        ("guardrail_blocked", {"level": "WARNING"}),
        ("prompt_leak_blocked", {"level": "WARNING"}),
        ("chat_flagged", {"level": "WARNING"}),
        ("approval", {"tool": "issue_refund", "decision": "approve"}),
        ("approval", {"tool": "issue_refund", "decision": "auto"}),
        ("approval", {"tool": "issue_refund", "decision": "reject"}),
        ("approval", {"tool": "create_ticket", "decision": "approve"}),
        ("error", {"level": "ERROR"}),
    ]
    for name, fields in entries:
        logs.log_event(path, name, thread_id="chat-1", **fields)
    assert logs.summarize_logs(path) == {
        "messages_in": 1, "messages_out": 1, "tool_calls": 2, "tool_errors": 1,
        "blocked": 2, "refunds_approved": 2, "refunds_rejected": 1, "errors": 1,
    }


def test_L7b_missing_file_returns_eight_zeros(tmp_path: Path) -> None:
    result = logs_module().summarize_logs(tmp_path / "absent.jsonl")
    assert set(result) == COUNTERS
    assert all(value == 0 for value in result.values())


def test_L8a_cli_logs_displays_summary(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(tmp_path)
    logs = logs_module()
    logs.log_event(tmp_path / "logs" / "copilot.jsonl", "message_in",
                   thread_id="chat-1", text="Hello", chars=5)
    output = run_logs_cli(monkeypatch, capsys, [])
    for key in COUNTERS:
        assert key in output
    assert "1" in output


def test_L8b_cli_last_twenty_readable_events(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(tmp_path)
    logs = logs_module()
    for number in range(25):
        logs.log_event(tmp_path / "logs" / "copilot.jsonl", "message_in",
                       thread_id="chat-1", text=f"entry-{number:02d}", chars=8)
    output = run_logs_cli(monkeypatch, capsys, ["--last", "20"])
    assert "entry-05" in output and "entry-24" in output
    assert "entry-04" not in output
    assert "message_in" in output
