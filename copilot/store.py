"""Plain-Python QuickBasket store operations."""

import json
import re
from pathlib import Path
from typing import Any

from copilot.config import store_today


def normalize_order_id(text: str) -> str | None:
    """Return the canonical order ID for the documented customer forms."""
    match = re.fullmatch(r"#?QB[- ]?(\d{4})", text, flags=re.IGNORECASE)
    if match is None:
        return None
    return f"QB-{match.group(1)}"


class Store:
    """Read supplied store data and keep each instance's actions separate."""

    def __init__(self, data_dir: str | Path = "data", today: str | None = None) -> None:
        folder = Path(data_dir)
        self.today = today if today is not None else store_today()
        self._orders: dict[str, dict[str, Any]] = {
            order["order_id"]: order
            for order in json.loads((folder / "orders.json").read_text(encoding="utf-8"))
        }
        self._products: dict[str, dict[str, Any]] = {
            product["sku"]: product
            for product in json.loads((folder / "products.json").read_text(encoding="utf-8"))
        }
        self._tickets: list[dict[str, Any]] = []
        self._refunds: list[dict[str, Any]] = []

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return this store's saved tickets."""
        return list(self._tickets)

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return this store's saved refunds."""
        return list(self._refunds)
