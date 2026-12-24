"""FastAPI endpoints for the in-process QuickBasket support agent."""

import hmac
import os
import secrets
import time
from collections import defaultdict, deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from pydantic import BaseModel, ConfigDict

from copilot.agent import build_api_agent
from copilot.config import (
    get_embeddings,
    get_model,
    get_phase2_settings,
    get_staff_credentials,
    get_vector_client,
)
from copilot.customer_agent import (
    CustomerContext,
    _create_customer_ticket,
    build_customer_agent,
    chat_once,
    detect_handover,
    load_customers,
)
from copilot.logs import log_event, summarize_logs
from copilot.safety import check_input, mask_pii
from copilot.store import Store


class ChatRequest(BaseModel):
    """Input for a staff chat turn."""

    thread_id: str
    message: str


class ApproveRequest(BaseModel):
    """A staff decision for one pending refund action."""

    thread_id: str
    decision: Literal["approve", "reject"]
    reason: str


class ApprovalDetails(BaseModel):
    """Safe projection of one pending human approval interrupt."""

    interrupt_id: str
    tool: str
    args: dict[str, Any]
    description: str


class PendingApprovalResponse(BaseModel):
    """One currently pending refund interrupt for the staff dashboard."""

    thread_id: str
    approval: ApprovalDetails


class ChatResponse(BaseModel):
    """Response shared by chat and approval continuation endpoints."""

    model_config = ConfigDict(extra="forbid")

    thread_id: str
    status: Literal["completed", "approval_required"]
    reply: str | None
    approval: ApprovalDetails | None


class TicketResponse(BaseModel):
    """Staff ticket projection, including persisted triage metadata when present."""

    ticket_id: str
    summary: str
    category: str
    priority: str
    order_id: str | None
    language: str | None = None
    needs_human: bool | None = None


class RefundResponse(BaseModel):
    """Existing in-memory refund record."""

    refund_id: str
    order_id: str
    sku: str
    reason: str
    amount: int | float


class LogSummaryResponse(BaseModel):
    """The fixed eight counters exposed by the existing log summary."""

    messages_in: int
    messages_out: int
    tool_calls: int
    tool_errors: int
    blocked: int
    refunds_approved: int
    refunds_rejected: int
    errors: int


class CustomerLoginRequest(BaseModel):
    """Pretend login credentials for one supplied fictional customer."""

    model_config = ConfigDict(extra="forbid")

    customer_id: str
    last4: str


class CustomerLoginResponse(BaseModel):
    """Token and minimal identity returned after a successful customer login."""

    model_config = ConfigDict(extra="forbid")

    token: str
    customer_id: str
    name: str


class StaffLoginRequest(BaseModel):
    """Credentials configured only on the trusted backend."""

    model_config = ConfigDict(extra="forbid")

    username: str
    password: str


class StaffLoginResponse(BaseModel):
    """Opaque app-local bearer session with the staff role."""

    model_config = ConfigDict(extra="forbid")

    token: str
    role: Literal["staff"]


class CustomerLogoutResponse(BaseModel):
    """Confirmation that one app-local customer token was revoked."""

    model_config = ConfigDict(extra="forbid")

    ok: bool


class CustomerChatRequest(BaseModel):
    """One customer message addressed to a customer-scoped chat ID."""

    model_config = ConfigDict(extra="forbid")

    chat_id: str
    message: str


class CustomerChatResponse(BaseModel):
    """Reply and current-turn references returned to a customer."""

    model_config = ConfigDict(extra="forbid")

    chat_id: str
    reply: str
    sources: list[str]
    ticket: dict[str, str] | None


class CustomerTicketsResponse(BaseModel):
    """Customer-visible ticket fields only."""

    model_config = ConfigDict(extra="forbid")

    tickets: list[dict[str, Any]]


def _build_resources(application: FastAPI, model: Any) -> None:
    """Build per-app agent resources around the selected model."""
    application.state.model = model
    application.state.agent = build_api_agent(
        model,
        application.state.store,
        checkpointer=application.state.checkpointer,
        log_path=application.state.log_path,
    )
    if application.state.desk is not None and application.state.search is not None:
        application.state.customer_agent = build_customer_agent(
            model,
            application.state.store,
            application.state.desk,
            application.state.search,
            application.state.customers,
            checkpointer=application.state.customer_checkpointer,
            log_path=application.state.log_path,
        )


def _build_default_customer_services(application: FastAPI) -> None:
    """Construct configured Phase 2 ticket/search services only at app startup."""
    from copilot.knowledge import HelpSearch
    from copilot.tickets import TicketDesk

    settings = get_phase2_settings()
    application.state.desk = application.state.desk or TicketDesk(log_path=application.state.log_path)
    if application.state.search is None:
        application.state.search = HelpSearch(
            get_vector_client(),
            get_embeddings(),
            collection=str(settings["pinecone_index"]),
            min_score=float(settings["min_score"]),
        )


def _mask_value(value: Any) -> Any:
    """Mask personal data recursively in values projected from tool arguments."""
    if isinstance(value, str):
        return mask_pii(value)
    if isinstance(value, dict):
        return {str(key): _mask_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_mask_value(item) for item in value]
    if isinstance(value, tuple):
        return [_mask_value(item) for item in value]
    return value


def _approval_value(value: Any, key: str, default: Any = None) -> Any:
    """Read one field from the installed LangChain interrupt value shape."""
    if isinstance(value, dict):
        return value.get(key, default)
    return getattr(value, key, default)


def _customer_id_for_token(application: FastAPI, authorization: str | None) -> str:
    """Resolve the app-local bearer token or reject the customer request."""
    scheme, separator, token = (authorization or "").partition(" ")
    customer_id = application.state.customer_tokens.get(token) if separator and scheme.casefold() == "bearer" else None
    if separator and scheme.casefold() == "bearer" and token in application.state.staff_tokens:
        raise HTTPException(status_code=403, detail="Customer permission is required.")
    if customer_id is None:
        raise HTTPException(status_code=401, detail="A valid customer session is required.")
    return customer_id


def _require_staff(application: FastAPI, authorization: str | None) -> None:
    """Require a valid staff bearer token, distinguishing authentication from role failure."""
    scheme, separator, token = (authorization or "").partition(" ")
    if not separator or scheme.casefold() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="A valid staff session is required.")
    if token in application.state.staff_tokens:
        return
    if token in application.state.customer_tokens:
        raise HTTPException(status_code=403, detail="Staff permission is required.")
    raise HTTPException(status_code=401, detail="A valid staff session is required.")


def _pending_response(application: FastAPI, thread_id: str, result: dict[str, Any]) -> ChatResponse:
    """Project the first LangGraph tool interrupt into the approved response shape."""
    interrupts = result.get("__interrupt__", ())
    if not interrupts:
        raise ValueError("No approval interrupt was returned.")
    interrupt = interrupts[0]
    value = interrupt.value
    approval = ApprovalDetails(
        interrupt_id=str(interrupt.id),
        tool=str(_approval_value(value, "name", "issue_refund")),
        args=_mask_value(_approval_value(value, "args", {})),
        description=mask_pii(str(_approval_value(value, "description", ""))),
    )
    application.state.pending_approvals[thread_id] = approval.interrupt_id
    application.state.pending_approval_details[thread_id] = approval
    return ChatResponse(
        thread_id=thread_id,
        status="approval_required",
        reply=None,
        approval=approval,
    )


def create_app(
    model: Any | None = None,
    store: Any | None = None,
    desk: Any | None = None,
    search: Any | None = None,
    customers: dict[str, dict[str, Any]] | None = None,
    log_path: str | Path = "logs/copilot.jsonl",
    frontend_origin: str | None = None,
    max_messages: int | None = None,
    *,
    data_dir: str | Path = "data",
    staff_credentials: tuple[str, str] | None = None,
) -> FastAPI:
    """Create isolated staff/customer API state while retaining legacy data_dir callers."""
    if staff_credentials is not None and (
        len(staff_credentials) != 2
        or not isinstance(staff_credentials[0], str)
        or not staff_credentials[0].strip()
        or not isinstance(staff_credentials[1], str)
        or not staff_credentials[1].strip()
    ):
        raise ValueError("STAFF_USERNAME and STAFF_PASSWORD must both be configured.")

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if application.state.model is None:
            if application.state.desk is None or application.state.search is None:
                _build_default_customer_services(application)
            _build_resources(application, get_model())
        yield

    application = FastAPI(
        title="QuickBasket Support API",
        version="1.0.0",
        lifespan=lifespan,
    )
    configured_origins = os.environ.get(
        "FRONTEND_ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    )
    allowed_origins = [origin.strip() for origin in configured_origins.split(",") if origin.strip()]
    allowed_origins.extend(
        origin.strip()
        for origin in (os.environ.get("FRONTEND_ORIGIN", ""), frontend_origin or "")
        if origin.strip() and origin.strip() not in allowed_origins
    )
    if any("*" in origin for origin in allowed_origins):
        raise ValueError("FRONTEND_ALLOWED_ORIGINS must use explicit origins; wildcard is forbidden.")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
        allow_credentials=False,
    )
    application.state.store = store if store is not None else Store(data_dir=data_dir)
    application.state.log_path = Path(log_path)
    application.state.checkpointer = InMemorySaver()
    application.state.customer_checkpointer = InMemorySaver()
    application.state.model = model
    application.state.agent = None
    application.state.customer_agent = None
    application.state.pending_approvals = {}
    application.state.pending_approval_details = {}
    application.state.customer_tokens: dict[str, str] = {}
    application.state.staff_tokens: set[str] = set()
    application.state.staff_credentials = staff_credentials
    application.state.customers = customers if customers is not None else load_customers()
    application.state.desk = desk
    application.state.search = search
    application.state.frontend_origin = frontend_origin
    if max_messages is None:
        try:
            max_messages = int(os.environ.get("MAX_MESSAGES_PER_10_MIN", "20"))
        except ValueError as exc:
            raise ValueError("MAX_MESSAGES_PER_10_MIN must be a positive integer.") from exc
    if max_messages <= 0:
        raise ValueError("MAX_MESSAGES_PER_10_MIN must be a positive integer.")
    application.state.max_messages = max_messages
    application.state.customer_message_times: dict[str, deque[float]] = defaultdict(deque)
    application.state.login_failure_times: dict[str, deque[float]] = defaultdict(deque)
    application.state.customer_locked_until: dict[str, float] = {}
    if model is not None:
        _build_resources(application, model)

    @application.post("/api/staff/login", response_model=StaffLoginResponse)
    def staff_login(request: StaffLoginRequest) -> StaffLoginResponse:
        """Issue a staff token only when submitted credentials match backend configuration."""
        try:
            configured = application.state.staff_credentials or get_staff_credentials()
        except RuntimeError:
            raise HTTPException(
                status_code=503, detail="Staff login is not configured.",
            ) from None
        if configured is None:
            raise HTTPException(status_code=503, detail="Staff login is not configured.")
        configured_username, configured_password = configured
        valid_username = hmac.compare_digest(
            request.username.encode("utf-8"), configured_username.encode("utf-8"),
        )
        valid_password = hmac.compare_digest(
            request.password.encode("utf-8"), configured_password.encode("utf-8"),
        )
        if not (valid_username and valid_password):
            raise HTTPException(status_code=401, detail="Invalid staff credentials.")
        token = secrets.token_urlsafe(32)
        application.state.staff_tokens.add(token)
        return StaffLoginResponse(token=token, role="staff")

    @application.post("/api/login", response_model=CustomerLoginResponse)
    def customer_login(request: CustomerLoginRequest) -> CustomerLoginResponse:
        """Issue a random token only for a valid supplied customer record."""
        from copilot.customer_agent import check_login

        now = time.monotonic()
        locked_until = application.state.customer_locked_until.get(request.customer_id, 0.0)
        if now < locked_until:
            log_event(
                application.state.log_path, "rate_limited", level="WARNING",
                customer_id=request.customer_id,
            )
            raise HTTPException(status_code=429, detail="Too many failed attempts. Try again later.")
        failures = application.state.login_failure_times[request.customer_id]
        while failures and failures[0] <= now - 600:
            failures.popleft()
        valid = check_login(application.state.customers, request.customer_id, request.last4)
        log_event(
            application.state.log_path,
            "login",
            level="INFO" if valid else "WARNING",
            customer_id=request.customer_id,
            ok=valid,
        )
        if not valid:
            failures.append(now)
            if len(failures) >= 5:
                application.state.customer_locked_until[request.customer_id] = now + 600
            raise HTTPException(status_code=401, detail="Wrong customer ID or digits.")
        application.state.login_failure_times.pop(request.customer_id, None)
        token = secrets.token_urlsafe(32)
        application.state.customer_tokens[token] = request.customer_id
        customer = application.state.customers[request.customer_id]
        return CustomerLoginResponse(
            token=token,
            customer_id=request.customer_id,
            name=str(customer["name"]),
        )

    @application.post("/api/logout", response_model=CustomerLogoutResponse)
    def customer_logout(authorization: str | None = Header(default=None)) -> CustomerLogoutResponse:
        """Revoke a token previously created by this app instance."""
        scheme, separator, token = (authorization or "").partition(" ")
        if separator and scheme.casefold() == "bearer" and token in application.state.staff_tokens:
            raise HTTPException(status_code=403, detail="Customer permission is required.")
        if not separator or scheme.casefold() != "bearer" or token not in application.state.customer_tokens:
            raise HTTPException(status_code=401, detail="A valid customer session is required.")
        del application.state.customer_tokens[token]
        return CustomerLogoutResponse(ok=True)

    @application.get("/api/health")
    def customer_health() -> dict[str, str]:
        return {"status": "ok"}

    @application.post("/api/chat", response_model=CustomerChatResponse)
    def customer_chat(
        request: CustomerChatRequest,
        authorization: str | None = Header(default=None),
    ) -> CustomerChatResponse:
        """Run an authenticated customer's turn and handle explicit handover first."""
        customer_id = _customer_id_for_token(application, authorization)
        now = time.monotonic()
        message_times = application.state.customer_message_times[customer_id]
        while message_times and message_times[0] <= now - 600:
            message_times.popleft()
        if len(message_times) >= application.state.max_messages:
            log_event(
                application.state.log_path, "rate_limited", level="WARNING",
                customer_id=customer_id,
            )
            raise HTTPException(
                status_code=429,
                detail="You have sent too many messages. Please wait a little and try again.",
            )
        message_times.append(now)
        if application.state.customer_agent is None:
            raise HTTPException(status_code=503, detail="Customer support is unavailable right now.")
        result_ticket: dict[str, str] | None = None
        handover_reason = (
            None if check_input(request.message) is not None else detect_handover(request.message)
        )
        if handover_reason is not None:
            if application.state.desk is None:
                raise HTTPException(status_code=503, detail="Customer support is unavailable right now.")
            handover = _create_customer_ticket(
                model=application.state.model,
                desk=application.state.desk,
                customers=application.state.customers,
                customer_id=customer_id,
                reason=handover_reason,
                summary=request.message,
            )
            if handover.get("ok"):
                result_ticket = {"ticket_id": str(handover["ticket_id"]),
                                 "status": str(handover["status"])}
                log_event(
                    application.state.log_path, "escalated", customer_id=customer_id,
                    reason=handover_reason, ticket_id=result_ticket["ticket_id"],
                )
        log_event(
            application.state.log_path, "message_in", customer_id=customer_id,
            thread_id=f"{customer_id}:{request.chat_id}",
            text=mask_pii(request.message), chars=len(mask_pii(request.message)),
        )
        try:
            turn = chat_once(application.state.customer_agent, customer_id, request.chat_id, request.message)
        except Exception:
            log_event(
                application.state.log_path, "error", level="ERROR", customer_id=customer_id,
                thread_id=f"{customer_id}:{request.chat_id}", where="customer_chat",
                error="Customer agent request failed.",
            )
            turn = {
                "reply": "Sorry, I could not complete that support lookup. I can create a ticket for our team to help.",
                "sources": [],
                "ticket": None,
            }
        ticket = result_ticket or turn["ticket"]
        reply = turn["reply"]
        if result_ticket is not None:
            suffix = f" Ticket {result_ticket['ticket_id']} is {result_ticket['status']}. Our team replies within 24 hours."
            if result_ticket["ticket_id"] not in reply:
                reply = reply.rstrip() + suffix
        log_event(
            application.state.log_path, "message_out", customer_id=customer_id,
            thread_id=f"{customer_id}:{request.chat_id}", text=reply,
            chars=len(reply),
        )
        return CustomerChatResponse(
            chat_id=request.chat_id,
            reply=reply,
            sources=turn["sources"],
            ticket=ticket,
        )

    @application.get("/api/tickets", response_model=CustomerTicketsResponse)
    def customer_tickets(authorization: str | None = Header(default=None)) -> CustomerTicketsResponse:
        """Return only the ticket records returned for the authenticated customer."""
        customer_id = _customer_id_for_token(application, authorization)
        if application.state.desk is None:
            raise HTTPException(status_code=503, detail="Customer tickets are unavailable right now.")
        allowed = {"ticket_id", "status", "summary", "staff_reply"}
        rows = application.state.desk.for_customer(customer_id)
        return CustomerTicketsResponse(tickets=[
            {key: mask_pii(str(value)) if isinstance(value, str) else value
             for key, value in row.items() if key in allowed}
            for row in rows
        ])

    @application.post("/chat", response_model=ChatResponse)
    def chat(
        request: ChatRequest,
        authorization: str | None = Header(default=None),
    ) -> ChatResponse:
        """Run one agent turn with history isolated by the supplied thread ID."""
        _require_staff(application, authorization)
        try:
            result = application.state.agent.invoke(
                {"messages": [{"role": "user", "content": request.message}]},
                config={"configurable": {"thread_id": request.thread_id}},
            )
            messages = result.get("messages", [])
            reply = next(
                (str(message.content) for message in reversed(messages)
                 if isinstance(message, AIMessage)),
                "",
            )
            if result.get("__interrupt__"):
                return _pending_response(application, request.thread_id, result)
            return ChatResponse(
                thread_id=request.thread_id,
                status="completed",
                reply=reply,
                approval=None,
            )
        except HTTPException:
            raise
        except Exception:
            log_event(
                application.state.log_path,
                "error",
                level="ERROR",
                thread_id=request.thread_id,
                where="api_chat",
                error="Agent request failed.",
            )
            raise HTTPException(
                status_code=500,
                detail="The support request could not be completed.",
            ) from None

    @application.post("/approve", response_model=ChatResponse)
    def approve(
        request: ApproveRequest,
        authorization: str | None = Header(default=None),
    ) -> ChatResponse:
        """Resume exactly the pending refund interrupt recorded for this thread."""
        _require_staff(application, authorization)
        interrupt_id = application.state.pending_approvals.get(request.thread_id)
        if interrupt_id is None:
            raise HTTPException(status_code=409, detail="No pending approval for this thread.")
        decision: dict[str, str] = {"type": request.decision}
        if request.decision == "reject":
            decision["message"] = request.reason
        try:
            log_event(
                application.state.log_path,
                "approval",
                thread_id=request.thread_id,
                tool="issue_refund",
                decision=request.decision,
                reason=request.reason,
            )
            result = application.state.agent.invoke(
                Command(resume={interrupt_id: decision}),
                config={"configurable": {"thread_id": request.thread_id}},
            )
            if result.get("__interrupt__"):
                return _pending_response(application, request.thread_id, result)
            application.state.pending_approvals.pop(request.thread_id, None)
            application.state.pending_approval_details.pop(request.thread_id, None)
            messages = result.get("messages", [])
            reply = next(
                (str(message.content) for message in reversed(messages)
                 if isinstance(message, AIMessage)),
                "",
            )
            return ChatResponse(
                thread_id=request.thread_id,
                status="completed",
                reply=reply,
                approval=None,
            )
        except HTTPException:
            raise
        except Exception:
            log_event(
                application.state.log_path,
                "error",
                level="ERROR",
                thread_id=request.thread_id,
                where="api_approve",
                error="Approval continuation failed.",
            )
            raise HTTPException(
                status_code=500,
                detail="The approval could not be processed.",
            ) from None

    @application.get("/approvals", response_model=list[PendingApprovalResponse])
    def approvals(authorization: str | None = Header(default=None)) -> list[PendingApprovalResponse]:
        """Return the app's current masked pending interrupts without changing them."""
        _require_staff(application, authorization)
        return [
            PendingApprovalResponse(thread_id=thread_id, approval=details)
            for thread_id, details in application.state.pending_approval_details.items()
        ]

    @application.get("/tickets", response_model=list[TicketResponse])
    def tickets(authorization: str | None = Header(default=None)) -> list[TicketResponse]:
        """Return existing staff tickets with privacy-masked summaries."""
        _require_staff(application, authorization)
        list_persisted = getattr(application.state.desk, "list_tickets", None)
        records = (
            list_persisted()
            if callable(list_persisted)
            else application.state.store.list_tickets()
        )
        return [
            TicketResponse(**{**ticket, "summary": mask_pii(ticket["summary"])})
            for ticket in records
        ]

    @application.get("/refunds", response_model=list[RefundResponse])
    def refunds(authorization: str | None = Header(default=None)) -> list[RefundResponse]:
        """Return existing paid refund records without changing refund state."""
        _require_staff(application, authorization)
        list_persisted = getattr(application.state.desk, "list_refunds", None)
        records = (
            list_persisted()
            if callable(list_persisted)
            else application.state.store.list_refunds()
        )
        return [RefundResponse(**refund) for refund in records]

    @application.get("/logs/summary", response_model=LogSummaryResponse)
    def log_summary(authorization: str | None = Header(default=None)) -> LogSummaryResponse:
        """Return the existing summary counters without changing log format."""
        _require_staff(application, authorization)
        return LogSummaryResponse(**summarize_logs(application.state.log_path))

    return application


app = create_app()
