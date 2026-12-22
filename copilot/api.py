"""FastAPI endpoints for the in-process QuickBasket support agent."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from langchain_core.messages import AIMessage
from pydantic import BaseModel, ConfigDict
from langgraph.checkpoint.memory import InMemorySaver

from copilot.agent import build_agent
from copilot.config import get_model
from copilot.logs import log_event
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


class ChatResponse(BaseModel):
    """Response shared by chat and approval continuation endpoints."""

    model_config = ConfigDict(extra="forbid")

    thread_id: str
    status: Literal["completed", "approval_required"]
    reply: str | None
    approval: ApprovalDetails | None


class TicketResponse(BaseModel):
    """Existing in-memory support ticket record."""

    ticket_id: str
    summary: str
    category: str
    priority: str
    order_id: str | None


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


def _build_resources(application: FastAPI, model: Any) -> None:
    """Build per-app agent resources around the selected model."""
    application.state.model = model
    application.state.agent = build_agent(
        model,
        application.state.store,
        checkpointer=application.state.checkpointer,
        log_path=application.state.log_path,
    )


def create_app(
    model: Any | None = None,
    data_dir: str | Path = "data",
    log_path: str | Path = "logs/copilot.jsonl",
) -> FastAPI:
    """Create an isolated API app; configured models load only during startup."""
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        if application.state.model is None:
            _build_resources(application, get_model())
        yield

    application = FastAPI(
        title="QuickBasket Support API",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.state.store = Store(data_dir=data_dir)
    application.state.log_path = Path(log_path)
    application.state.checkpointer = InMemorySaver()
    application.state.model = model
    application.state.agent = None
    application.state.pending_approvals = {}
    if model is not None:
        _build_resources(application, model)

    @application.post("/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        """Run one agent turn with history isolated by the supplied thread ID."""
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
                raise HTTPException(status_code=409, detail="Refund approval handling is unavailable.")
            return ChatResponse(
                thread_id=request.thread_id,
                status="completed",
                reply=reply,
                approval=None,
            )
        except HTTPException:
            raise
        except Exception as exc:
            log_event(
                application.state.log_path,
                "error",
                level="ERROR",
                thread_id=request.thread_id,
                where="api_chat",
                error="Agent request failed.",
            )
            raise HTTPException(status_code=500, detail="The support request could not be completed.") from exc

    @application.post("/approve", response_model=ChatResponse)
    def approve(_request: ApproveRequest) -> ChatResponse:
        raise HTTPException(status_code=409, detail="No pending approval for this thread.")

    @application.get("/tickets", response_model=list[TicketResponse])
    def tickets() -> list[TicketResponse]:
        raise HTTPException(status_code=501, detail="Ticket endpoint is not implemented yet.")

    @application.get("/refunds", response_model=list[RefundResponse])
    def refunds() -> list[RefundResponse]:
        raise HTTPException(status_code=501, detail="Refund endpoint is not implemented yet.")

    @application.get("/logs/summary", response_model=LogSummaryResponse)
    def log_summary() -> LogSummaryResponse:
        raise HTTPException(status_code=501, detail="Log summary endpoint is not implemented yet.")

    return application


app = create_app()
