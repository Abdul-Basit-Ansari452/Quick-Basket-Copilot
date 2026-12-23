"""Customer identity helpers and agent contracts for the Phase 2 assistant."""

from __future__ import annotations

import hmac
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CustomerContext:
    """Identity supplied only by the authenticated backend session."""

    customer_id: str


def load_customers(path: str | Path = "data/customers.json") -> dict[str, dict[str, Any]]:
    """Load the supplied fictional customer records keyed by customer ID."""
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    return {str(record["customer_id"]): record for record in records}


def check_login(
    customers: dict[str, dict[str, Any]], customer_id: str, last4: str,
) -> bool:
    """Return whether ID and phone suffix match one supplied customer record."""
    customer = customers.get(customer_id)
    if customer is None or not isinstance(last4, str):
        return False
    phone_digits = re.sub(r"\D", "", str(customer.get("phone", "")))
    expected = phone_digits[-4:]
    return len(expected) == 4 and hmac.compare_digest(expected, last4)
