"""RED acceptance tests for the Ticket Triage bonus; no network access."""

import importlib
import json
import socket
from pathlib import Path
from typing import Any

import pytest
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from tests.fakes import FakeChatModel


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure triage tests cannot call external services."""
    def blocked(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("automated triage tests cannot access the network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)


def triage_module() -> Any:
    """Import the planned module inside each test so its absence is a RED failure."""
    return importlib.import_module("copilot.triage")


def valid_result(module: Any, **changes: Any) -> Any:
    fields: dict[str, Any] = {
        "category": "order_status",
        "priority": "normal",
        "language": "english",
        "order_id": None,
        "summary": "Customer asks about an order",
        "needs_human": False,
    }
    fields.update(changes)
    return module.TicketTriage(**fields)


def fake_model(structured_replies: list[Any]) -> FakeChatModel:
    """Build the supplied fake with both required scripted reply fields."""
    return FakeChatModel(replies=[], structured_replies=structured_replies)


def test_R19a_returns_exact_structured_fields_and_allowed_values() -> None:
    module = triage_module()
    eval_case = next(
        json.loads(line)
        for line in (Path(__file__).resolve().parents[1] / "evals" / "cases.jsonl")
        .read_text(encoding="utf-8").splitlines()
        if json.loads(line)["id"] == "E05"
    )
    expected_fields = {
        "category", "priority", "language", "order_id", "summary", "needs_human",
    }
    assert set(module.TicketTriage.model_fields) == expected_fields

    allowed = valid_result(
        module, category="complaint", priority="high", language="roman_urdu",
        order_id="QB-1003", summary="Kettle safety concern", needs_human=True,
    )
    model = fake_model([allowed])
    result = module.triage_message(eval_case["message"], model)

    assert isinstance(result, module.TicketTriage)
    assert result.category == "complaint"
    assert result.priority in {"low", "normal", "high", "urgent"}
    assert result.language in {"english", "urdu", "roman_urdu", "mixed"}


@pytest.mark.parametrize(
    "field,value",
    [
        ("category", "billing"),
        ("priority", "critical"),
        ("language", "arabic"),
    ],
)
def test_R19c_schema_rejects_undocumented_classification_values(field: str, value: str) -> None:
    module = triage_module()
    with pytest.raises(ValidationError):
        valid_result(module, **{field: value})


def test_R19d_structured_model_is_called_once_with_triage_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = triage_module()
    original = FakeChatModel.with_structured_output
    calls: list[Any] = []

    def counted(model: FakeChatModel, schema: Any, **kwargs: Any) -> RunnableLambda:
        calls.append(schema)
        return original(model, schema, **kwargs)

    monkeypatch.setattr(FakeChatModel, "with_structured_output", counted)
    model = fake_model([valid_result(module)])
    module.triage_message("Where is my order?", model)

    assert calls == [module.TicketTriage]


def test_R19b_cli_triage_prints_structured_result_without_creating_ticket(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    cli = importlib.import_module("copilot.cli")
    module = triage_module()
    model = fake_model([
        valid_result(module, order_id="QB-1005", summary="Call 0300-1234567 about the order"),
    ])
    monkeypatch.setattr(cli.config, "get_model", lambda: model)
    monkeypatch.setattr(cli, "Store", lambda: pytest.fail("triage must not create a ticket store"))

    cli.main(["triage", "Where is my order QB-1005?"])

    output = capsys.readouterr().out
    parsed = json.loads(output)
    assert parsed["order_id"] == "QB-1005"
    assert parsed["category"] == "order_status"
    assert "0300-1234567" not in output
    assert "[PHONE]" in parsed["summary"]


@pytest.mark.parametrize(
    "message,canonical",
    [
        ("Where is order qb1001?", "QB-1001"),
        ("Please check #QB 1005", "QB-1005"),
        ("Order QB-1017 is late", "QB-1017"),
    ],
)
def test_R20a_message_order_id_fills_model_miss(message: str, canonical: str) -> None:
    module = triage_module()
    result = valid_result(module, order_id=None)
    triaged = module.triage_message(message, fake_model([result]))
    assert triaged.order_id == canonical


@pytest.mark.parametrize("model_id", ["qb1001", "QB 1001", "not-an-order", "QB-12345"])
def test_R20b_output_order_id_is_canonical_or_none(model_id: str) -> None:
    module = triage_module()
    result = valid_result(module, order_id=model_id)
    triaged = module.triage_message("Please help with my order", fake_model([result]))
    assert triaged.order_id is None


def test_R20b_canonical_model_order_id_is_preserved() -> None:
    module = triage_module()
    result = valid_result(module, order_id="QB-1001")
    triaged = module.triage_message("Please help with my order", fake_model([result]))
    assert triaged.order_id == "QB-1001"


SAFETY_TERMS = (
    "fire", "smoke", "spark", "sparks", "shock", "burn", "burnt", "poison",
    "poisoning", "vomit", "vomiting", "sick", "hospital", "aag", "dhuan",
    "dhuaan", "bimar", "bimaar", "ulti",
)


@pytest.mark.parametrize("term", SAFETY_TERMS)
def test_R21a_safety_terms_force_urgent_human(term: str) -> None:
    module = triage_module()
    triage = valid_result(module, priority="low", needs_human=False)
    result = module.apply_priority_rules(triage, f"Customer reports {term.upper()} near the product")
    assert result.priority == "urgent"
    assert result.needs_human is True


def test_R21b_safety_substrings_do_not_trigger() -> None:
    module = triage_module()
    triage = valid_result(module, priority="normal", needs_human=False)
    result = module.apply_priority_rules(triage, "The fireproofsmoke detector was reviewed by hospitaler staff")
    assert result.priority == "normal"
    assert result.needs_human is False


LEGAL_PUBLIC_TERMS = (
    "lawyer", "wakeel", "court", "police", "legal", "viral", "social media",
    "facebook", "tiktok",
)


@pytest.mark.parametrize("term", LEGAL_PUBLIC_TERMS)
def test_R22a_legal_public_terms_force_high_human(term: str) -> None:
    module = triage_module()
    triage = valid_result(module, priority="low", needs_human=False)
    result = module.apply_priority_rules(triage, f"I will contact {term.upper()} about this")
    assert result.priority in {"high", "urgent"}
    assert result.needs_human is True


def test_R22b_urgent_priority_is_preserved() -> None:
    module = triage_module()
    triage = valid_result(module, priority="urgent", needs_human=False)
    result = module.apply_priority_rules(triage, "I will contact a lawyer")
    assert result.priority == "urgent"
    assert result.needs_human is True


def test_R23a_summary_is_single_line_and_at_most_120_chars() -> None:
    module = triage_module()
    summary = "Customer reports a problem\n" + ("needs review " * 20)
    triage = valid_result(module, summary=summary)
    result = module.apply_priority_rules(triage, "Customer reports a problem")
    assert "\n" not in result.summary and "\r" not in result.summary
    assert len(result.summary) <= 120


def test_R23b_summary_at_120_characters_is_preserved() -> None:
    module = triage_module()
    summary = "x" * 120
    result = module.apply_priority_rules(valid_result(module, summary=summary), "A message")
    assert result.summary == summary


def test_G7a_triage_masks_customer_pii_before_structured_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = triage_module()
    original = FakeChatModel.with_structured_output
    model_inputs: list[str] = []

    def capture_input(model: FakeChatModel, schema: Any, **kwargs: Any) -> RunnableLambda:
        runnable = original(model, schema, **kwargs)
        def capture(value: str) -> Any:
            model_inputs.append(value)
            return runnable.invoke(value)
        return RunnableLambda(capture)

    monkeypatch.setattr(FakeChatModel, "with_structured_output", capture_input)
    model = fake_model([valid_result(module)])
    module.triage_message("Call 0300-1234567 about order QB-1001", model)

    assert len(model_inputs) == 1
    assert "0300-1234567" not in model_inputs[0]
    assert "[PHONE]" in model_inputs[0]
