"""JSON Lines activity logs for support chats."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any


def log_event(
    path: str | Path, event: str, level: str = "INFO", **fields: Any,
) -> dict[str, Any]:
    """Append one event to the selected JSONL file and return the record."""
    record = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "level": level,
        "event": event,
        **fields,
    }
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record
