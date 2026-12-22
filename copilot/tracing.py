"""Opt-in, privacy-minimized LangSmith tracing for the support agent.

The tracer projects every callback payload before LangSmith's Run object is
created. Customer text, tool arguments/results, model output and approval
reasons are never passed to the tracing SDK.
"""

from __future__ import annotations

import hashlib
import os
import secrets
from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import uuid4
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, LLMResult
from langchain_core.tracers.langchain import LangChainTracer
from langsmith import Client

REFUSAL = "Sorry, I can't help with that. I can help with your QuickBasket orders, products, delivery and refunds."
_SAFE_TOOLS = {"get_order", "find_products", "check_refund", "issue_refund", "create_ticket"}
_SAFE_NAMES = {"LangGraph", "FakeChatModel", "ChatOpenAI", "RunnableSequence", "agent"}


def is_tracing_enabled() -> bool:
    """Return true only for explicit opt-in with a configured LangSmith key."""
    load_dotenv()
    requested = os.getenv("LANGSMITH_TRACING", "").strip().casefold() == "true"
    return requested and bool(os.getenv("LANGSMITH_API_KEY", "").strip())


def _new_client() -> Client:
    """Create the SDK client from environment configuration without exposing it."""
    return Client(api_key=None, auto_batch_tracing=False)


def _find_thread_id(value: Any) -> str | None:
    """Find a thread identifier in callback config without retaining its value."""
    if isinstance(value, Mapping):
        for key, item in value.items():
            if str(key) in {"thread_id", "thread_ts"} and isinstance(item, (str, int)):
                return str(item)
        for item in value.values():
            found = _find_thread_id(item)
            if found:
                return found
    elif isinstance(value, (list, tuple)):
        for item in value:
            found = _find_thread_id(item)
            if found:
                return found
    return None


def _resume_decision(value: Any) -> str | None:
    """Retain only the staff decision enum from a LangGraph resume command."""
    if hasattr(value, "resume"):
        value = value.resume
    if isinstance(value, Mapping):
        if value.get("type") in {"approve", "reject"}:
            return str(value["type"])
        decisions = value.get("decisions")
        if isinstance(decisions, list):
            for decision in decisions:
                if isinstance(decision, Mapping) and decision.get("type") in {"approve", "reject"}:
                    return str(decision["type"])
        for item in value.values():
            found = _resume_decision(item)
            if found:
                return found
    return None


class _SanitizingClient:
    """Final allowlist boundary for any LangSmith RunTree export path."""

    def __init__(self, client: Any, salt: bytes) -> None:
        self._client = client
        self._salt = salt

    @property
    def otel_exporter(self) -> Any:
        return getattr(self._client, "otel_exporter", None)

    def _safe_payload(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key in ("id", "parent_run_id", "trace_id", "dotted_order", "start_time", "end_time", "run_type"):
            if key in payload:
                result[key] = payload[key]
        name = payload.get("name")
        if isinstance(name, str):
            if name in _SAFE_TOOLS or name in {"guardrail_blocked", "approval_required", "completed"}:
                result["name"] = name
            elif "FakeChatModel" in name or "quickbasket-fake" in name:
                result["name"] = "FakeChatModel"
            elif "ChatOpenAI" in name:
                result["name"] = "ChatOpenAI"
            elif "LangGraph" in name:
                result["name"] = "LangGraph"
            elif name.lower() in {"model", "llm"}:
                result["name"] = "model"
            else:
                result["name"] = "agent"
        for key in ("inputs", "outputs"):
            if key in payload:
                raw = payload.get(key)
                if key == "outputs" and isinstance(raw, Mapping) and raw.get("outcome") in {
                    "guardrail_blocked", "approval_required", "completed",
                }:
                    safe_output = {"outcome": raw["outcome"]}
                    if raw.get("staff_decision") in {"approve", "reject"}:
                        safe_output["staff_decision"] = raw["staff_decision"]
                    result[key] = safe_output
                else:
                    result[key] = _safe_outcome(raw) if key == "outputs" else {"redacted": True}
        extra = payload.get("extra")
        metadata = extra.get("metadata") if isinstance(extra, Mapping) else payload.get("metadata")
        token = metadata.get("thread_token") if isinstance(metadata, Mapping) else None
        if isinstance(token, str):
            result["extra"] = {"metadata": {"thread_token": token}}
        else:
            result["extra"] = {"metadata": {}}
        if "tags" in payload:
            result["tags"] = []
        return result

    def create_run(self, **payload: Any) -> Any:
        return self._client.create_run(**self._safe_payload(payload))

    def update_run(self, run_id: Any = None, **payload: Any) -> Any:
        """Forward the SDK's required run identifier separately from safe fields."""
        if run_id is None:
            run_id = payload.pop("run_id", payload.pop("id", None))
        if run_id is None:
            raise TypeError("update_run() missing required run_id")
        safe_payload = self._safe_payload(payload)
        safe_payload.pop("id", None)
        safe_payload.pop("run_id", None)
        return self._client.update_run(run_id, **safe_payload)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)


def _safe_outcome(value: Any) -> dict[str, str]:
    text = str(value)
    if REFUSAL in text:
        return {"outcome": "guardrail_blocked"}
    if "__interrupt__" in text or "Interrupt(" in text or "approval_required" in text:
        return {"outcome": "approval_required"}
    return {"outcome": "completed"}


class PrivacySafeLangChainTracer(LangChainTracer):
    """LangChain tracer that sends only structural, non-customer data."""

    def __init__(self, *, client: Any, **kwargs: Any) -> None:
        self._thread_salt = secrets.token_bytes(32)
        self._pending_outcomes: dict[str, dict[str, str]] = {}
        super().__init__(client=_SanitizingClient(client, self._thread_salt), **kwargs)

    def _thread_token(self, thread_id: str) -> str:
        return hashlib.sha256(self._thread_salt + thread_id.encode("utf-8")).hexdigest()[:20]

    def record_thread_outcome(self, thread_id: str, outcome: str, decision: str | None = None) -> None:
        """Accept only fixed structural outcome and decision values."""
        if outcome not in {"guardrail_blocked", "approval_required", "completed"}:
            return
        value = {"outcome": outcome}
        if decision in {"approve", "reject"}:
            value["staff_decision"] = decision
        now = datetime.now(UTC)
        try:
            self.client.create_run(
                id=uuid4(), name=outcome, run_type="event", start_time=now,
                end_time=now, inputs={"redacted": True}, outputs=value,
                extra={"metadata": {"thread_token": self._thread_token(thread_id)}},
                tags=[],
            )
        except Exception:
            # Optional observability never affects the support or refund path.
            return

    def _safe_name(self, name: str | None, serialized: Any = None) -> str:
        serialized_name = serialized.get("name") if isinstance(serialized, Mapping) else None
        serialized_id = serialized.get("id") if isinstance(serialized, Mapping) else None
        candidate = serialized_name or serialized_id or name
        if isinstance(candidate, (list, tuple)):
            candidate = ".".join(str(part) for part in candidate)
        if candidate in _SAFE_TOOLS:
            return str(candidate)
        if candidate in _SAFE_NAMES:
            return str(candidate)
        if isinstance(candidate, str) and candidate.startswith("LangGraph"):
            return "LangGraph"
        if isinstance(candidate, str) and ("FakeChatModel" in candidate or "quickbasket-fake" in candidate):
            return "FakeChatModel"
        if isinstance(candidate, str) and "ChatOpenAI" in candidate:
            return "ChatOpenAI"
        if isinstance(candidate, str) and candidate.lower() in {"model", "chatopenai"}:
            return "model"
        if isinstance(candidate, str) and candidate.lower() in {"tool", "tools"}:
            return "tool"
        if isinstance(candidate, str) and candidate.lower() in {"chain", "agent"}:
            return "agent"
        return "run"

    def _safe_metadata(self, metadata: Mapping[str, Any] | None, **values: Any) -> dict[str, Any]:
        thread_id = _find_thread_id(metadata) or _find_thread_id(values)
        result: dict[str, Any] = {}
        if thread_id is not None:
            result["thread_token"] = self._thread_token(thread_id)
        return result

    def copy_with_metadata_defaults(
        self, *, metadata: Mapping[str, str] | None = None, tags: list[str] | None = None,
    ) -> PrivacySafeLangChainTracer:
        copied = super().copy_with_metadata_defaults(metadata={}, tags=[])
        if isinstance(copied, PrivacySafeLangChainTracer):
            copied._thread_salt = self._thread_salt
        return copied

    def on_chain_start(
        self, serialized: dict[str, Any], inputs: dict[str, Any], *, run_id: Any,
        tags: list[str] | None = None, parent_run_id: Any = None,
        metadata: dict[str, Any] | None = None, run_type: str | None = None,
        name: str | None = None, **kwargs: Any,
    ) -> Any:
        safe_name = self._safe_name(name, serialized)
        safe_inputs: dict[str, Any] = {"redacted": True}
        decision = _resume_decision(inputs)
        if decision:
            safe_inputs = {"staff_decision": decision}
        safe_metadata = self._safe_metadata(metadata, **kwargs)
        return super().on_chain_start(
            {"name": safe_name}, safe_inputs, run_id=run_id, tags=[],
            parent_run_id=parent_run_id, metadata=safe_metadata, run_type=run_type,
            name=safe_name,
        )

    def on_chain_end(
        self, outputs: dict[str, Any], *, run_id: Any,
        inputs: dict[str, Any] | None = None, **kwargs: Any,
    ) -> Any:
        safe = self._pending_outcomes.pop(str(run_id), _safe_outcome(outputs))
        decision = _resume_decision(inputs)
        if decision:
            safe["staff_decision"] = decision
        return super().on_chain_end(safe, run_id=run_id, inputs={"redacted": True})

    def on_chain_error(
        self, error: BaseException, *, inputs: dict[str, Any] | None = None,
        run_id: Any, **kwargs: Any,
    ) -> Any:
        return super().on_chain_error(Exception("Run failed."), inputs={"redacted": True}, run_id=run_id)

    def on_chat_model_start(
        self, serialized: dict[str, Any], messages: list[list[Any]], *, run_id: Any,
        tags: list[str] | None = None, parent_run_id: Any = None,
        metadata: dict[str, Any] | None = None, name: str | None = None, **kwargs: Any,
    ) -> Any:
        safe_messages = [[SystemMessage(content="[REDACTED]"), HumanMessage(content="[REDACTED]")]]
        safe_name = self._safe_name(name or "model", serialized)
        return super().on_chat_model_start(
            {"name": safe_name}, safe_messages, run_id=run_id, tags=[],
            parent_run_id=parent_run_id,
            metadata=self._safe_metadata(metadata, **kwargs), name=safe_name,
        )

    def on_llm_start(
        self, serialized: dict[str, Any], prompts: list[str], *, run_id: Any,
        tags: list[str] | None = None, parent_run_id: Any = None,
        metadata: dict[str, Any] | None = None, name: str | None = None, **kwargs: Any,
    ) -> Any:
        safe_name = self._safe_name(name or "model", serialized)
        return super().on_llm_start(
            {"name": safe_name}, ["[REDACTED]"], run_id=run_id, tags=[],
            parent_run_id=parent_run_id,
            metadata=self._safe_metadata(metadata, **kwargs), name=safe_name,
        )

    def on_llm_end(self, response: Any, *, run_id: Any, **kwargs: Any) -> Any:
        safe = LLMResult(generations=[[ChatGeneration(message=AIMessage(content="[REDACTED]"))]])
        return super().on_llm_end(safe, run_id=run_id)

    def on_llm_error(self, error: BaseException, *, run_id: Any, **kwargs: Any) -> Any:
        return super().on_llm_error(Exception("Model call failed."), run_id=run_id)

    def on_tool_start(
        self, serialized: dict[str, Any], input_str: str, *, run_id: Any,
        tags: list[str] | None = None, parent_run_id: Any = None,
        metadata: dict[str, Any] | None = None, name: str | None = None,
        inputs: dict[str, Any] | None = None, **kwargs: Any,
    ) -> Any:
        candidate = name or (serialized.get("name") if isinstance(serialized, Mapping) else None)
        safe_name = candidate if candidate in _SAFE_TOOLS else "tool"
        return super().on_tool_start(
            {"name": safe_name}, "[REDACTED]", run_id=run_id, tags=[],
            parent_run_id=parent_run_id,
            metadata=self._safe_metadata(metadata, **kwargs), name=safe_name,
            inputs={"redacted": True},
        )

    def on_tool_end(self, output: Any, *, run_id: Any, **kwargs: Any) -> Any:
        return super().on_tool_end("[REDACTED]", run_id=run_id)

    def on_tool_error(self, error: BaseException, *, run_id: Any, **kwargs: Any) -> Any:
        return super().on_tool_error(Exception("Tool call failed."), run_id=run_id)

    def on_custom_event(
        self, name: str, data: Any, *, run_id: Any, tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None, **kwargs: Any,
    ) -> None:
        safe_name = name if name in {"guardrail_blocked", "approval_required", "staff_decision"} else "event"
        safe_data: dict[str, Any] = {"outcome": safe_name}
        if safe_name == "staff_decision":
            decision = _resume_decision(data)
            if decision:
                safe_data["staff_decision"] = decision
        self._pending_outcomes[str(run_id)] = safe_data
        return None


def create_privacy_tracer() -> PrivacySafeLangChainTracer | None:
    """Construct an opt-in sanitized tracer; return None when disabled."""
    if not is_tracing_enabled():
        return None
    return PrivacySafeLangChainTracer(client=_new_client())
