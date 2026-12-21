"""Plain-Python QuickBasket store operations."""

import re


def normalize_order_id(text: str) -> str | None:
    """Return the canonical order ID for the documented customer forms."""
    match = re.fullmatch(r"#?QB[- ]?(\d{4})", text, flags=re.IGNORECASE)
    if match is None:
        return None
    return f"QB-{match.group(1)}"
