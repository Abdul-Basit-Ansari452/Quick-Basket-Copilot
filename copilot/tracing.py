"""Environment-controlled configuration for optional LangSmith tracing."""

import os

from dotenv import load_dotenv


def is_tracing_enabled() -> bool:
    """Return whether safe external LangSmith tracing is configured."""
    load_dotenv()
    requested = os.getenv("LANGSMITH_TRACING", "").strip().casefold() == "true"
    has_key = bool(os.getenv("LANGSMITH_API_KEY", "").strip())
    return requested and has_key
