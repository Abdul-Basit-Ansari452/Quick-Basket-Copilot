"""Scripted chat model for offline agent tests."""

from collections.abc import Sequence
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda


class FakeChatModel(BaseChatModel):
    """Return scripted replies and record each model request."""

    replies: list[AIMessage]
    received_messages: list[list[BaseMessage]] = []
    structured_replies: list[Any] = []

    @property
    def _llm_type(self) -> str:
        return "quickbasket-fake"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.received_messages.append(list(messages))
        if not self.replies:
            raise AssertionError("FakeChatModel ran out of scripted replies")
        return ChatResult(generations=[ChatGeneration(message=self.replies.pop(0))])

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "FakeChatModel":
        """Accept tool binding for LangChain's create_agent."""
        return self

    def with_structured_output(self, schema: Any, **kwargs: Any) -> RunnableLambda:
        """Return one scripted object for optional triage tests."""
        def next_reply(_input: Any) -> Any:
            if not self.structured_replies:
                raise AssertionError("FakeChatModel ran out of structured replies")
            return self.structured_replies.pop(0)

        return RunnableLambda(next_reply)
