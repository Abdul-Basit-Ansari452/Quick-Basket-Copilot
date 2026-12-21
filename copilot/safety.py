"""Privacy helpers shared by store data and later chat guardrails."""

import re


def mask_pii(text: str) -> str:
    """Replace supported card, CNIC, email, and phone forms with R5 labels."""
    patterns = (
        (r"(?<!\d)(?:\d{16}|\d{4}(?:[ -]\d{4}){3})(?!\d)", "[CARD]"),
        (r"(?<!\d)\d{5}-\d{7}-\d(?!\d)", "[CNIC]"),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[EMAIL]"),
        (r"(?<![\w+])(?:\+92[ -]*3\d{2}[ -]*\d{7}|03\d{2}[ -]*\d{7})(?!\d)", "[PHONE]"),
    )
    for pattern, label in patterns:
        text = re.sub(pattern, label, text)
    return text
