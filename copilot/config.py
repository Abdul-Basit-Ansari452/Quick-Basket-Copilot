"""Environment settings and the single model construction point."""

import math
import os
from typing import TypeAlias
from urllib.parse import urlsplit

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_openai import OpenAIEmbeddings
from pinecone import Pinecone
from sqlalchemy import Engine, create_engine


Phase2Setting: TypeAlias = str | int | float


def store_today() -> str:
    """Return the store's configured date as text."""
    load_dotenv()
    return os.getenv("STORE_TODAY", "2026-12-21")


def get_staff_credentials() -> tuple[str, str] | None:
    """Read optional staff credentials without including them in general settings."""
    load_dotenv()
    username = os.getenv("STAFF_USERNAME", "").strip()
    password = os.getenv("STAFF_PASSWORD", "")
    if not username and not password.strip():
        return None
    if not username or not password.strip():
        raise RuntimeError("STAFF_USERNAME and STAFF_PASSWORD must both be configured.")
    return username, password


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


def get_embeddings() -> OpenAIEmbeddings:
    """Create the configured OpenAI embedding client without making a request."""
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY", "").strip():
        raise RuntimeError("OPENAI_API_KEY is missing. Set it in .env.")
    embedding_model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small").strip()
    if embedding_model != "text-embedding-3-small":
        raise RuntimeError("EMBEDDING_MODEL must be text-embedding-3-small.")
    embedding_dimension = os.getenv("EMBEDDING_DIM", "1536").strip()
    try:
        parsed_dimension = int(embedding_dimension)
    except ValueError as exc:
        raise RuntimeError("EMBEDDING_DIM must be 1536.") from exc
    if parsed_dimension != 1536:
        raise RuntimeError("EMBEDDING_DIM must be 1536.")
    return OpenAIEmbeddings(
        model=embedding_model,
        dimensions=parsed_dimension,
    )


def get_vector_client() -> Pinecone:
    """Create a Pinecone SDK client; this does not access an index or the network."""
    load_dotenv()
    api_key = os.getenv("PINECONE_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("PINECONE_API_KEY is missing. Set it in .env.")
    if not os.getenv("PINECONE_INDEX", "").strip():
        raise RuntimeError("PINECONE_INDEX is missing. Set it in .env.")
    if not os.getenv("PINECONE_NAMESPACE", "").strip():
        raise RuntimeError("PINECONE_NAMESPACE is missing. Set it in .env.")
    return Pinecone(api_key=api_key)


def get_database_engine() -> Engine:
    """Create a lazy SQLAlchemy engine for Neon using the Psycopg 3 URL scheme."""
    load_dotenv()
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL is missing. Set a PostgreSQL URL in .env.")
    if not database_url.startswith("postgresql+psycopg://"):
        raise RuntimeError("DATABASE_URL must use the postgresql+psycopg:// scheme.")
    parsed_url = urlsplit(database_url)
    if not parsed_url.netloc or parsed_url.path in {"", "/"}:
        raise RuntimeError("DATABASE_URL must include a PostgreSQL host and database name.")
    return create_engine(database_url, pool_pre_ping=True)


def get_phase2_settings() -> dict[str, Phase2Setting]:
    """Read and validate non-secret Phase 2 runtime settings.

    This deliberately excludes API keys and DATABASE_URL from its returned
    mapping so callers cannot accidentally log or expose credentials.
    """
    load_dotenv()
    embedding_model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small").strip()
    if embedding_model != "text-embedding-3-small":
        raise RuntimeError("EMBEDDING_MODEL must be text-embedding-3-small.")
    embedding_dimension = os.getenv("EMBEDDING_DIM", "1536").strip()
    try:
        parsed_dimension = int(embedding_dimension)
    except ValueError as exc:
        raise RuntimeError("EMBEDDING_DIM must be 1536.") from exc
    if parsed_dimension != 1536:
        raise RuntimeError("EMBEDDING_DIM must be 1536.")

    index_name = os.getenv("PINECONE_INDEX", "").strip()
    if not index_name:
        raise RuntimeError("PINECONE_INDEX is missing. Set it in .env.")
    namespace = os.getenv("PINECONE_NAMESPACE", "").strip()
    if not namespace:
        raise RuntimeError("PINECONE_NAMESPACE is missing. Set it in .env.")

    min_score_text = os.getenv("MIN_SCORE", "0.6").strip()
    try:
        minimum_score = float(min_score_text)
    except ValueError as exc:
        raise RuntimeError("MIN_SCORE must be a number.") from exc
    if not math.isfinite(minimum_score):
        raise RuntimeError("MIN_SCORE must be a finite number.")

    frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000").strip()
    parsed_origin = urlsplit(frontend_origin)
    if (
        parsed_origin.scheme not in {"http", "https"}
        or not parsed_origin.netloc
        or parsed_origin.path not in {"", "/"}
        or parsed_origin.query
        or parsed_origin.fragment
    ):
        raise RuntimeError("FRONTEND_ORIGIN must be an absolute HTTP or HTTPS origin.")

    message_limit_text = os.getenv("MAX_MESSAGES_PER_10_MIN", "20").strip()
    try:
        message_limit = int(message_limit_text)
    except ValueError as exc:
        raise RuntimeError("MAX_MESSAGES_PER_10_MIN must be a positive integer.") from exc
    if message_limit <= 0:
        raise RuntimeError("MAX_MESSAGES_PER_10_MIN must be a positive integer.")

    return {
        "embedding_model": embedding_model,
        "embedding_dim": parsed_dimension,
        "pinecone_index": index_name,
        "pinecone_namespace": namespace,
        "min_score": minimum_score,
        "frontend_origin": frontend_origin,
        "max_messages_per_10_min": message_limit,
    }


if __name__ == "__main__":
    print(get_model().invoke("Reply with one short greeting.").content)
