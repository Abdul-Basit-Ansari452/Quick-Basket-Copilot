"""Environment settings and the single model construction point."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter


def store_today() -> str:
    """Return the store's configured date as text."""
    load_dotenv()
    return os.getenv("STORE_TODAY", "2026-12-21")


def get_model() -> BaseChatModel:
    """Create the configured OpenAI chat model with retries and rate limiting."""
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is missing. Set it in .env.")
    model_name = os.getenv("MODEL", "")
    if not model_name or not model_name.startswith("openai:") or not model_name.split(":", 1)[1]:
        raise RuntimeError("MODEL is missing or invalid. Set MODEL=openai:<model-name> in .env.")
    try:
        requests_per_minute = int(os.getenv("REQUESTS_PER_MINUTE", "6"))
    except ValueError as exc:
        raise RuntimeError("REQUESTS_PER_MINUTE must be a positive integer.") from exc
    if requests_per_minute <= 0:
        raise RuntimeError("REQUESTS_PER_MINUTE must be a positive integer.")
    limiter = InMemoryRateLimiter(
        requests_per_second=requests_per_minute / 60,
        max_bucket_size=1,
    )
    return init_chat_model(model_name, max_retries=2, rate_limiter=limiter)


if __name__ == "__main__":
    print(get_model().invoke("Reply with one short greeting.").content)
