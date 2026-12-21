"""LangChain support agent using one supplied QuickBasket store."""

import json
from pathlib import Path
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import BaseTool, tool
from langgraph.checkpoint.memory import InMemorySaver

from copilot.store import Store


TOOL_NAMES = [
    "get_order", "find_products", "check_refund", "issue_refund", "create_ticket",
]


def _store_tools(store: Store) -> list[BaseTool]:
    """Bind documented support actions to this store instance."""

    @tool
    def get_order(order_id: str) -> str:
        """Look up an order by customer order ID; use for any order fact."""
        result = store.get_order(order_id)
        return json.dumps(result) if result is not None else "not found"

    @tool
    def find_products(query: str) -> str:
        """Search supplied products by name or SKU text for availability and price."""
        return json.dumps(store.find_products(query))

    @tool
    def check_refund(order_id: str, sku: str, reason: str) -> str:
        """Check refund eligibility and amount for an order, item SKU, and reason."""
        return json.dumps(store.check_refund(order_id, sku, reason))

    @tool
    def issue_refund(order_id: str, sku: str, reason: str) -> str:
        """Issue one item-line refund after staff approval and store revalidation."""
        return json.dumps(store.issue_refund(order_id, sku, reason))

    @tool
    def create_ticket(
        summary: str, category: str, priority: str, order_id: str | None = None,
    ) -> str:
        """Create a staff ticket with summary, category, priority, and optional order ID."""
        return json.dumps(store.create_ticket(summary, category, priority, order_id))

    return [get_order, find_products, check_refund, issue_refund, create_ticket]


def build_agent(
    model: BaseChatModel,
    store: Store,
    checkpointer: Any = None,
    log_path: str | Path = "logs/copilot.jsonl",
) -> Any:
    """Build a support agent with the passed model and per-agent conversation state."""
    del log_path  # Logging is connected in its dedicated implementation task.
    return create_agent(
        model=model,
        tools=_store_tools(store),
        checkpointer=checkpointer if checkpointer is not None else InMemorySaver(),
        middleware=[HumanInTheLoopMiddleware(
            interrupt_on={"issue_refund": {"allowed_decisions": ["approve", "reject"]}},
        )],
    )
