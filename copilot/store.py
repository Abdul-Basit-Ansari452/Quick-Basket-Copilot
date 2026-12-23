"""Plain-Python QuickBasket store operations."""

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from copilot.config import store_today
from copilot.safety import mask_pii


def normalize_order_id(text: str) -> str | None:
    """Return the canonical order ID for the documented customer forms."""
    match = re.fullmatch(r"#?QB[- ]?(\d{4})", text, flags=re.IGNORECASE)
    if match is None:
        return None
    return f"QB-{match.group(1)}"


class Store:
    """Read supplied store data and keep each instance's actions separate."""

    def __init__(
        self,
        data_dir: str | Path = "data",
        today: str | None = None,
        refund_repository: Any | None = None,
    ) -> None:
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
        customers_path = folder / "customers.json"
        customers = json.loads(customers_path.read_text(encoding="utf-8")) if customers_path.is_file() else []
        self._customer_by_order = {
            normalize_order_id(str(order_id)): customer["customer_id"]
            for customer in customers
            for order_id in customer.get("order_ids", [])
            if normalize_order_id(str(order_id)) is not None
        }
        self._refund_repository = refund_repository
        self._tickets: list[dict[str, Any]] = []
        self._refunds: list[dict[str, Any]] = []

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Return a known order with product details and a masked phone."""
        canonical_id = normalize_order_id(order_id)
        order = self._orders.get(canonical_id) if canonical_id is not None else None
        if order is None:
            return None

        phone_digits = re.sub(r"\D", "", order["phone"])
        masked_phone = f"{phone_digits[:4]}-*****{phone_digits[-2:]}"
        items = []
        for line in order["items"]:
            product = self._products[line["sku"]]
            items.append({
                "sku": line["sku"],
                "name": product["name"],
                "category": product["category"],
                "qty": line["qty"],
                "price": line["price"],
                "line_total": line["qty"] * line["price"],
            })
        return {
            "order_id": order["order_id"],
            "customer_name": order["customer_name"],
            "phone": masked_phone,
            "area": order["area"],
            "note": mask_pii(order["note"]),
            "status": order["status"],
            "placed_on": order["placed_on"],
            "delivered_on": order["delivered_on"],
            "items": items,
            "delivery_fee": order["delivery_fee"],
            "total": order["total"],
        }

    def use_refund_repository(self, refund_repository: Any) -> None:
        """Attach the Feature 6 durable repository for this Store instance."""
        self._refund_repository = refund_repository

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Find up to five products by case-insensitive name or SKU substring."""
        needle = query.strip().casefold()
        if not needle:
            return []
        matches = []
        for product in self._products.values():
            if needle in product["name"].casefold() or needle in product["sku"].casefold():
                matches.append({
                    "sku": product["sku"],
                    "name": product["name"],
                    "category": product["category"],
                    "price": product["price"],
                    "in_stock": product["in_stock"],
                })
            if len(matches) == 5:
                break
        return matches

    def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Check every refund rule before a refund is offered."""
        canonical_id = normalize_order_id(order_id)
        order = self._orders.get(canonical_id) if canonical_id is not None else None
        if order is None:
            return {"eligible": False, "amount": 0, "message": "Order not found."}
        if order["status"] != "delivered":
            return {"eligible": False, "amount": 0, "message": "Order is not delivered."}
        line = next(
            (item for item in order["items"] if item["sku"].casefold() == sku.casefold()),
            None,
        )
        if line is None:
            return {"eligible": False, "amount": 0, "message": "Item is not in this order."}
        already_refunded = any(
            refund["order_id"] == canonical_id and refund["sku"] == line["sku"]
            for refund in self._refunds
        )
        if self._refund_repository is not None:
            try:
                already_refunded = already_refunded or self._refund_repository.has_item(
                    canonical_id, line["sku"],
                )
            except SQLAlchemyError:
                return {"eligible": False, "amount": 0, "message": "Refund could not be checked."}
        if already_refunded:
            return {"eligible": False, "amount": 0, "message": "Item line was already refunded."}
        normalized_reason = re.sub(r"[ -]+", "_", reason.strip().casefold())
        allowed_reasons = {
            "damaged", "wrong_item", "missing", "expired", "not_working", "changed_mind",
        }
        if normalized_reason not in allowed_reasons:
            return {"eligible": False, "amount": 0, "message": "Refund reason is not allowed."}
        allowed_categories = {
            "damaged": {"fresh", "grocery", "household", "electronics"},
            "wrong_item": {"fresh", "grocery", "household", "electronics"},
            "missing": {"fresh", "grocery", "household", "electronics"},
            "expired": {"fresh", "grocery"},
            "not_working": {"electronics"},
            "changed_mind": {"grocery", "household"},
        }
        category = self._products[line["sku"]]["category"]
        if category not in allowed_categories[normalized_reason]:
            return {"eligible": False, "amount": 0, "message": "Reason does not apply to this item."}
        delivery_day = date.fromisoformat(order["delivered_on"])
        elapsed_days = (date.fromisoformat(self.today) - delivery_day).days
        deadline_days = 1 if category == "fresh" else 7
        if elapsed_days < 0 or elapsed_days > deadline_days:
            return {"eligible": False, "amount": 0, "message": "Refund time limit has passed."}
        return {
            "eligible": True,
            "amount": line["qty"] * line["price"],
            "message": "Eligible for refund.",
        }

    def issue_refund(
        self,
        order_id: str,
        sku: str,
        reason: str,
        customer_id: str | None = None,
        ticket_id: str | None = None,
        session: Session | None = None,
    ) -> dict[str, Any]:
        """Recheck all refund rules and save one successful line refund."""
        decision = self.check_refund(order_id, sku, reason)
        if not decision["eligible"]:
            return {"ok": False, "error": decision["message"]}
        canonical_id = normalize_order_id(order_id)
        order = self._orders[canonical_id]
        line = next(item for item in order["items"] if item["sku"].casefold() == sku.casefold())
        normalized_reason = re.sub(r"[ -]+", "_", reason.strip().casefold())
        if self._refund_repository is not None:
            owner_id = self._customer_by_order.get(canonical_id)
            if customer_id is not None and owner_id is not None and customer_id != owner_id:
                return {"ok": False, "error": "Order not found."}
            if owner_id is None:
                return {"ok": False, "error": "Order owner could not be verified."}
            try:
                row = {
                    "customer_id": owner_id,
                    "order_id": canonical_id,
                    "sku": line["sku"],
                    "reason": normalized_reason,
                    "amount": decision["amount"],
                    "ticket_id": ticket_id,
                }
                saved = (
                    self._refund_repository.save_paid(row, session=session)
                    if session is not None
                    else self._refund_repository.save_paid(row)
                )
            except (IntegrityError, SQLAlchemyError):
                if session is not None:
                    raise
                return {"ok": False, "error": "Refund could not be saved."}
            if not saved.get("ok"):
                return {"ok": False, "error": str(saved.get("error", "Item line was already refunded."))}
            return {"ok": True, "refund_id": saved["refund_id"], "amount": decision["amount"]}

        refund_id = f"RF-{len(self._refunds) + 1:04d}"
        self._refunds.append({
            "refund_id": refund_id,
            "order_id": canonical_id,
            "sku": line["sku"],
            "reason": normalized_reason,
            "amount": decision["amount"],
        })
        return {"ok": True, "refund_id": refund_id, "amount": decision["amount"]}

    def create_ticket(
        self,
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> dict[str, Any]:
        """Validate and save a support ticket in this store."""
        if not 1 <= len(summary) <= 200:
            return {"ok": False, "error": "Summary must be 1 to 200 characters."}
        categories = {
            "order_status", "refund", "delivery_problem", "product_question", "complaint", "other",
        }
        if category not in categories:
            return {"ok": False, "error": "Ticket category is not allowed."}
        if priority not in {"low", "normal", "high", "urgent"}:
            return {"ok": False, "error": "Ticket priority is not allowed."}
        canonical_id = None
        if order_id is not None:
            canonical_id = normalize_order_id(order_id)
            if canonical_id not in self._orders:
                return {"ok": False, "error": "Order not found."}
        ticket_id = f"T-{len(self._tickets) + 1:04d}"
        self._tickets.append({
            "ticket_id": ticket_id,
            "summary": summary,
            "category": category,
            "priority": priority,
            "order_id": canonical_id,
        })
        return {"ok": True, "ticket_id": ticket_id}

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return this store's saved tickets."""
        return list(self._tickets)

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return this store's saved refunds."""
        if self._refund_repository is not None:
            return self._refund_repository.list_refunds()
        return list(self._refunds)
