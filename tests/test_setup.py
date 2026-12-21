"""Checks for technical setup requirements S4, S6 and S7."""

import json
from pathlib import Path

from langchain.agents import create_agent
from langchain_core.messages import AIMessage
from langchain_core.tools import tool

from copilot import config
from tests.fakes import FakeChatModel


def test_S7_data_files_load_with_expected_counts() -> None:
    root = Path(__file__).resolve().parents[1]
    assert len(json.loads((root / "data" / "orders.json").read_text(encoding="utf-8"))) == 25
    assert len(json.loads((root / "data" / "products.json").read_text(encoding="utf-8"))) == 20


def test_S7_fake_model_calls_one_tool_inside_agent() -> None:
    @tool
    def echo(text: str) -> str:
        """Return the given text unchanged."""
        return text

    model = FakeChatModel(replies=[
        AIMessage(content="", tool_calls=[{"name": "echo", "args": {"text": "hello"}, "id": "call-1"}]),
        AIMessage(content="done"),
    ])
    agent = create_agent(model, tools=[echo])
    result = agent.invoke({"messages": [{"role": "user", "content": "echo hello"}]})
    assert result["messages"][-1].content == "done"
    assert any(message.content == "hello" for message in result["messages"])
    assert len(model.received_messages) == 2


def test_S7_settings_are_read_from_environment(monkeypatch) -> None:
    sentinel = object()
    captured = {}

    def fake_init(model_name: str, **kwargs: object) -> object:
        captured["model_name"] = model_name
        captured.update(kwargs)
        return sentinel

    monkeypatch.setenv("OPENAI_API_KEY", "test-only-key")
    monkeypatch.setenv("MODEL", "openai:test-model")
    monkeypatch.setenv("STORE_TODAY", "2026-12-21")
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "6")
    monkeypatch.setattr(config, "init_chat_model", fake_init)
    assert config.store_today() == "2026-12-21"
    assert config.get_model() is sentinel
    assert captured["model_name"] == "openai:test-model"
    assert captured["max_retries"] == 2
    assert captured["rate_limiter"].requests_per_second == 0.1
