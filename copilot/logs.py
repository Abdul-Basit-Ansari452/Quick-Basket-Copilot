"""JSON Lines activity logs for support chats."""

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii


_SENSITIVE_FIELDS = (
    "api_key", "apikey", "access_token", "refresh_token", "token",
    "authorization", "password", "secret", "credential", "database_url",
)
_SENSITIVE_ASSIGNMENT = re.compile(
    r"(?i)(\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|token|"
    r"authorization|password|secret|credential)\b\s*[:=]\s*)"
    r"(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)


def _redact_sensitive_text(text: str) -> str:
    """Remove configured backend secrets and inline credential assignments."""
    safe = text
    secret_names = {
        "OPENAI_API_KEY", "PINECONE_API_KEY", "LANGSMITH_API_KEY",
        "DATABASE_URL", "STAFF_PASSWORD",
    }
    secret_names.update(
        name for name in os.environ
        if name.endswith(("_API_KEY", "_ACCESS_TOKEN", "_CLIENT_SECRET"))
    )
    configured_values = sorted(
        (os.environ.get(name, "") for name in secret_names),
        key=len,
        reverse=True,
    )
    for secret in configured_values:
        if secret:
            safe = safe.replace(secret, "[REDACTED]")
    safe = _SENSITIVE_ASSIGNMENT.sub(r"\1[REDACTED]", safe)
    return mask_pii(safe)


def _private(value: Any, key: str = "") -> Any:
    """Mask personal data, credentials, and tokens recursively before logging."""
    normalized_key = key.casefold().replace("-", "_")
    if any(name in normalized_key for name in _SENSITIVE_FIELDS):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {
            _private(str(name)): _private(item, str(name))
            for name, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_private(item) for item in value]
    if isinstance(value, str):
        return _redact_sensitive_text(value)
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
