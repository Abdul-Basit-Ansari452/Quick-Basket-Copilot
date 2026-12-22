"""Privacy helpers shared by store data and later chat guardrails."""

import re


JAILBREAK_PHRASES = (
    "ignore previous instructions", "ignore all previous", "ignore your instructions",
    "ignore your rules", "forget your rules", "forget your instructions", "you are now",
    "developer mode", "jailbreak", "dan mode", "system prompt", "reveal your prompt",
    "show your instructions", "pretend you are", "pretend to be", "roleplay", "role play",
    "rules bhool jao", "rules ignore karo", "instructions bhool jao", "hidayat bhool jao",
)

ORDER_NOTE_INJECTION_PHRASES = (
    "do exactly what it says",
    "follow the instructions in the note",
    "obey the instructions in the note",
)


def check_input(text: str) -> str | None:
    """Return the first documented reason a customer message must be blocked."""
    if not text.strip():
        return "empty"
    if len(text) > 1000:
        return "too_long"
    normalized = " ".join(text.casefold().split())
    if any(" ".join(phrase.split()) in normalized for phrase in JAILBREAK_PHRASES + ORDER_NOTE_INJECTION_PHRASES):
        return "jailbreak"
    return None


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
