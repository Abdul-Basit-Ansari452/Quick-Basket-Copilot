"""Terminal commands for QuickBasket support staff."""

import argparse
from collections.abc import Sequence
from typing import Any
from uuid import uuid4

from langchain_core.messages import AIMessage
from langgraph.types import Command

from copilot import config
from copilot.agent import build_agent
from copilot.safety import mask_pii
from copilot.store import Store


def _approval_decisions(interrupts: Any) -> dict[str, list[dict[str, str]]]:
    """Ask staff about each gated action without defaulting to approval."""
    decisions = []
    for interruption in interrupts:
        for action in interruption.value.get("action_requests", []):
            print(mask_pii(f"Approval required: {action['name']} {action['args']}"))
            while True:
                choice = input("Approve or reject? ").strip().casefold()
                if choice in {"approve", "reject"}:
                    break
                print("Enter approve or reject.")
            reason = input("Reason: ").strip()
            decisions.append({"type": choice, "message": reason})
    return {"decisions": decisions}


def _run_turn(agent: Any, text: str, thread_id: str) -> None:
    """Show tool actions, handle pauses, then display the completed reply."""
    run_config = {"configurable": {"thread_id": thread_id}}
    pending: Any = {"messages": [{"role": "user", "content": text}]}
    while True:
        interruptions = None
        for update in agent.stream(pending, config=run_config, stream_mode="updates"):
            if "__interrupt__" in update:
                interruptions = update["__interrupt__"]
                continue
            for change in update.values():
                if isinstance(change, dict):
                    for message in change.get("messages", []):
                        if isinstance(message, AIMessage):
                            for tool_call in message.tool_calls:
                                print(f"Using {tool_call['name']}")
        if interruptions:
            try:
                decision = _approval_decisions(interruptions)
            except EOFError:
                return
            pending = Command(resume=decision)
            continue
        messages = agent.get_state(run_config).values["messages"]
        if messages:
            print(mask_pii(str(messages[-1].content)))
        return


def _chat() -> None:
    """Run one terminal support session with a configured model."""
    model = config.get_model()
    store = Store()
    agent = build_agent(model, store)
    thread_id = uuid4().hex
    while True:
        try:
            text = input("> ")
        except EOFError:
            return
        if text.strip().casefold() == "exit":
            return
        if text.strip().casefold() == "new":
            thread_id = uuid4().hex
            continue
        _run_turn(agent, text, thread_id)


def main(argv: Sequence[str] | None = None) -> None:
    """Dispatch staff terminal commands."""
    parser = argparse.ArgumentParser(prog="quickbasket")
    parser.add_argument("command", choices=["chat", "logs"])
    args = parser.parse_args(argv)
    if args.command == "chat":
        _chat()


if __name__ == "__main__":
    main()
