"""Terminal commands for QuickBasket support staff."""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from uuid import uuid4

from langchain_core.messages import AIMessage
from langgraph.types import Command

from copilot import config
from copilot.agent import build_agent
from copilot.logs import _private, summarize_logs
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


def _show_logs(last: int | None) -> None:
    """Show either aggregate counts or a bounded set of recent safe events."""
    path = Path("logs/copilot.jsonl")
    if last is None:
        for name, count in summarize_logs(path).items():
            print(f"{name}: {count}")
        return
    if not path.is_file():
        return
    lines = path.read_text(encoding="utf-8").splitlines()[-last:]
    for line in lines:
        record = _private(json.loads(line))
        details = " ".join(
            f"{key}={value}" for key, value in record.items()
            if key not in {"time", "level", "event"}
        )
        print(f"{record['time']} {record['level']} {record['event']} {details}")


def _triage(text: str) -> None:
    """Print one structured triage result using the configured model."""
    from copilot.triage import triage_message

    result = triage_message(text, config.get_model())
    print(mask_pii(json.dumps(result.model_dump(), ensure_ascii=False)))


def main(argv: Sequence[str] | None = None) -> None:
    """Dispatch staff terminal commands."""
    parser = argparse.ArgumentParser(prog="quickbasket")
    parser.add_argument("command", choices=["chat", "logs", "triage", "rebuild-index"])
    parser.add_argument("message", nargs="?")
    parser.add_argument("--last", type=int)
    args = parser.parse_args(argv)
    if args.last is not None and args.last < 1:
        parser.error("--last must be a positive integer")
    if args.command == "rebuild-index":
        if args.message is not None:
            parser.error("rebuild-index does not accept a message argument")
        if args.last is not None:
            parser.error("rebuild-index does not accept --last")
        from copilot.knowledge import build_index

        settings = config.get_phase2_settings()
        result = build_index(
            config.get_vector_client(),
            config.get_embeddings(),
            collection=str(settings["pinecone_index"]),
        )
        print(f"Indexed {result['pages']} pages into {result['chunks']} chunks.")
    elif args.command == "chat":
        if args.message is not None:
            parser.error("chat does not accept a message argument")
        _chat()
    elif args.command == "logs":
        if args.message is not None:
            parser.error("logs does not accept a message argument")
        _show_logs(args.last)
    else:
        if args.last is not None:
            parser.error("triage does not accept --last")
        if args.message is None:
            parser.error("triage requires one quoted customer message")
        _triage(args.message)


if __name__ == "__main__":
    main()
