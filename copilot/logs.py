"""JSON Lines activity logs for support chats."""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii


def _private(value: Any, key: str = "") -> Any:
    """Mask personal data recursively and omit configured API key values."""
    if key.casefold() in {"api_key", "openai_api_key"}:
        return "[REDACTED]"
    if isinstance(value, dict):
        return {
            _private(str(name)): _private(item, str(name))
            for name, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_private(item) for item in value]
    if isinstance(value, str):
        api_key = os.getenv("OPENAI_API_KEY")
        safe = value.replace(api_key, "[REDACTED]") if api_key else value
        return mask_pii(safe)
    return value


def log_event(
    path: str | Path, event: str, level: str = "INFO", **fields: Any,
) -> dict[str, Any]:
    """Append one event to the selected JSONL file and return the record."""
    details = _private(fields)
    if event in {"message_in", "message_out"} and isinstance(details.get("text"), str):
        details["text"] = details["text"][:500]
    if event == "guardrail_blocked" and isinstance(details.get("text"), str):
        details["text"] = details["text"][:200]
    record = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "level": level,
        "event": event,
        **details,
    }
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def summarize_logs(path: str | Path) -> dict[str, int]:
    """Count the eight documented event totals; a missing log is empty."""
    totals = {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }
    source = Path(path)
    if not source.is_file():
        return totals
    with source.open(encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            event = record.get("event")
            if event == "message_in":
                totals["messages_in"] += 1
            elif event == "message_out":
                totals["messages_out"] += 1
            elif event == "tool_call":
                totals["tool_calls"] += 1
                if record.get("ok") is False:
                    totals["tool_errors"] += 1
            elif event in {"guardrail_blocked", "prompt_leak_blocked"}:
                totals["blocked"] += 1
            elif event == "approval" and record.get("tool") == "issue_refund":
                if record.get("decision") in {"approve", "auto"}:
                    totals["refunds_approved"] += 1
                elif record.get("decision") == "reject":
                    totals["refunds_rejected"] += 1
            if record.get("level") == "ERROR":
                totals["errors"] += 1
    return totals
