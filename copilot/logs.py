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
        return {name: _private(item, str(name)) for name, item in value.items()}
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
