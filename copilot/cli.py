"""Terminal commands for QuickBasket support staff."""

import argparse
from collections.abc import Sequence
from uuid import uuid4

from copilot import config
from copilot.agent import build_agent
from copilot.store import Store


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
        result = agent.invoke(
            {"messages": [{"role": "user", "content": text}]},
            config={"configurable": {"thread_id": thread_id}},
        )
        print(result["messages"][-1].content)


def main(argv: Sequence[str] | None = None) -> None:
    """Dispatch staff terminal commands."""
    parser = argparse.ArgumentParser(prog="quickbasket")
    parser.add_argument("command", choices=["chat", "logs"])
    args = parser.parse_args(argv)
    if args.command == "chat":
        _chat()


if __name__ == "__main__":
    main()
