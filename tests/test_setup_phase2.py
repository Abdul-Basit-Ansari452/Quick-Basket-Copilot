"""Offline RED tests for the approved Phase 2 setup configuration."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import subprocess
import tomllib
from typing import Any

import pytest

from copilot import config


ROOT = Path(__file__).resolve().parents[1]


def _required_config(name: str) -> Callable[..., Any]:
    """Return a planned setup entrypoint or fail clearly before implementation."""
    function = getattr(config, name, None)
    assert callable(function), f"copilot.config.{name} is not implemented"
    return function


def test_SET1_phase2_dependencies_match_approved_stack() -> None:
    manifest = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dependencies = manifest["project"]["dependencies"]
    package_names = {dependency.split(">", 1)[0].split("=", 1)[0] for dependency in dependencies}

    assert "langchain" in package_names
    assert any(dependency.startswith("langchain>=1.7,<2") for dependency in dependencies)
    assert {"langchain-openai", "langchain-pinecone", "pinecone"} <= package_names
    assert {"sqlalchemy", "alembic", "psycopg[binary]", "fastapi", "uvicorn"} <= package_names
    assert not package_names.intersection(
        {"langchain-qdrant", "qdrant-client", "langchain-google-genai", "langchain-community"}
    )


def test_SET2_env_example_has_phase2_settings_and_empty_secret_placeholders() -> None:
    values: dict[str, str] = {}
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value

    assert values["MODEL"] == "openai:gpt-4o-mini"
    assert values["EMBEDDING_MODEL"] == "text-embedding-3-small"
    assert values["EMBEDDING_DIM"] == "1536"
    assert values["PINECONE_INDEX"]
    assert values["PINECONE_NAMESPACE"]
    assert values["DATABASE_URL"] == ""
    assert values["FRONTEND_ALLOWED_ORIGINS"] == (
        "http://localhost:3000,http://127.0.0.1:3000"
    )
    assert values["OPENAI_API_KEY"] == ""
    assert values["PINECONE_API_KEY"] == ""
    assert values["LANGSMITH_API_KEY"] == ""


def test_SET3_env_and_database_artifacts_are_git_ignored() -> None:
    ignored_results = [
        subprocess.run(
            ["git", "check-ignore", "--quiet", path],
            cwd=ROOT,
            check=False,
        )
        for path in (".env", "db/quickbasket.db")
    ]
    tracked_env = subprocess.run(
        ["git", "ls-files", "--error-unmatch", ".env"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert all(result.returncode == 0 for result in ignored_results)
    assert tracked_env.returncode != 0


def test_SET4_openai_embedding_configuration_uses_1536_dimensions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OpenAI embedding settings are selected without constructing a real client."""
    captured: dict[str, object] = {}
    sentinel = object()

    def fake_embeddings(**kwargs: object) -> object:
        captured.update(kwargs)
        return sentinel

    monkeypatch.setenv("OPENAI_API_KEY", "test-placeholder")
    monkeypatch.setenv("EMBEDDING_MODEL", "text-embedding-3-small")
    monkeypatch.setenv("EMBEDDING_DIM", "1536")
    monkeypatch.setattr(config, "OpenAIEmbeddings", fake_embeddings, raising=False)

    embeddings = _required_config("get_embeddings")()

    assert embeddings is sentinel
    assert captured.get("model") == "text-embedding-3-small"
    assert captured.get("dimensions") == 1536


def test_SET4_phase2_runtime_settings_are_read_and_validated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EMBEDDING_MODEL", "text-embedding-3-small")
    monkeypatch.setenv("EMBEDDING_DIM", "1536")
    monkeypatch.setenv("PINECONE_INDEX", "quickbasket-help")
    monkeypatch.setenv("PINECONE_NAMESPACE", "help")
    monkeypatch.setenv("MIN_SCORE", "0.6")
    monkeypatch.setenv("FRONTEND_ORIGIN", "http://localhost:3000")
    monkeypatch.setenv("MAX_MESSAGES_PER_10_MIN", "20")

    settings = _required_config("get_phase2_settings")()

    assert settings["embedding_model"] == "text-embedding-3-small"
    assert settings["embedding_dim"] == 1536
    assert settings["pinecone_index"] == "quickbasket-help"
    assert settings["pinecone_namespace"] == "help"
    assert settings["min_score"] == 0.6
    assert settings["frontend_origin"] == "http://localhost:3000"
    assert settings["max_messages_per_10_min"] == 20
    assert "PINECONE_API_KEY" not in settings
    assert "DATABASE_URL" not in settings


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("PINECONE_NAMESPACE", "", "PINECONE_NAMESPACE"),
        ("MIN_SCORE", "not-a-number", "MIN_SCORE"),
        ("MAX_MESSAGES_PER_10_MIN", "0", "MAX_MESSAGES_PER_10_MIN"),
        ("FRONTEND_ORIGIN", "not an origin", "FRONTEND_ORIGIN"),
    ],
)
def test_SET4_invalid_phase2_runtime_settings_fail_clearly(
    monkeypatch: pytest.MonkeyPatch,
    key: str,
    value: str,
    message: str,
) -> None:
    for setting, default in {
        "EMBEDDING_MODEL": "text-embedding-3-small",
        "EMBEDDING_DIM": "1536",
        "PINECONE_INDEX": "quickbasket-help",
        "PINECONE_NAMESPACE": "help",
        "MIN_SCORE": "0.6",
        "FRONTEND_ORIGIN": "http://localhost:3000",
        "MAX_MESSAGES_PER_10_MIN": "20",
    }.items():
        monkeypatch.setenv(setting, default)
    monkeypatch.setenv(key, value)

    with pytest.raises(RuntimeError, match=message):
        _required_config("get_phase2_settings")()


@pytest.mark.parametrize(
    ("environment", "message"),
    [
        (
            {
                "OPENAI_API_KEY": "",
                "EMBEDDING_MODEL": "text-embedding-3-small",
                "EMBEDDING_DIM": "1536",
            },
            "OPENAI_API_KEY",
        ),
        (
            {
                "OPENAI_API_KEY": "test-placeholder",
                "EMBEDDING_MODEL": "",
                "EMBEDDING_DIM": "1536",
            },
            "EMBEDDING_MODEL",
        ),
        (
            {
                "OPENAI_API_KEY": "test-placeholder",
                "EMBEDDING_MODEL": "text-embedding-3-small",
                    "EMBEDDING_DIM": "768",
            },
                "1536",
        ),
    ],
)
def test_SET4_missing_or_invalid_embedding_configuration_fails_clearly(
    monkeypatch: pytest.MonkeyPatch,
    environment: dict[str, str],
    message: str,
) -> None:
    """Required embedding settings fail with an actionable, non-secret error."""
    for key, value in environment.items():
        monkeypatch.setenv(key, value)

    with pytest.raises((RuntimeError, ValueError), match=message):
        _required_config("get_embeddings")()


def test_SET4_pinecone_configuration_uses_key_index_and_namespace_without_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pinecone setup passes configuration to a fake factory, never a live SDK."""
    captured: dict[str, object] = {}
    sentinel = object()

    def fake_pinecone(*, api_key: str) -> object:
        captured["api_key_set"] = bool(api_key)
        return sentinel

    monkeypatch.setenv("PINECONE_API_KEY", "test-placeholder")
    monkeypatch.setenv("PINECONE_INDEX", "quickbasket-help")
    monkeypatch.setenv("PINECONE_NAMESPACE", "help")
    monkeypatch.setattr(config, "Pinecone", fake_pinecone, raising=False)

    client = _required_config("get_vector_client")()

    assert client is sentinel
    assert captured.get("api_key_set") is True


@pytest.mark.parametrize(
    ("environment", "message"),
    [
        (
            {
                "PINECONE_API_KEY": "",
                "PINECONE_INDEX": "quickbasket-help",
                "PINECONE_NAMESPACE": "help",
            },
            "PINECONE_API_KEY",
        ),
        (
            {
                "PINECONE_API_KEY": "test-placeholder",
                "PINECONE_INDEX": "",
                "PINECONE_NAMESPACE": "help",
            },
            "PINECONE_INDEX",
        ),
    ],
)
def test_SET4_missing_pinecone_configuration_fails_clearly(
    monkeypatch: pytest.MonkeyPatch,
    environment: dict[str, str],
    message: str,
) -> None:
    for key, value in environment.items():
        monkeypatch.setenv(key, value)

    with pytest.raises(RuntimeError, match=message):
        _required_config("get_vector_client")()


def test_SET4_neon_database_configuration_uses_injected_url_without_connecting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SQLAlchemy engine creation is mocked and remains lazy/offline."""
    captured: dict[str, object] = {}
    sentinel = object()

    def fake_create_engine(url: str, **kwargs: object) -> object:
        captured["url"] = url
        captured.update(kwargs)
        return sentinel

    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://db.invalid/quickbasket",
    )
    monkeypatch.setattr(config, "create_engine", fake_create_engine, raising=False)

    engine = _required_config("get_database_engine")()

    assert engine is sentinel
    assert captured.get("url") == (
        "postgresql+psycopg://db.invalid/quickbasket"
    )


@pytest.mark.parametrize(
    ("database_url", "message"),
    [
        ("", "DATABASE_URL"),
        ("sqlite:///local.db", "postgresql"),
        ("postgresql+psycopg://", "DATABASE_URL"),
    ],
)
def test_SET4_missing_or_invalid_neon_database_url_fails_clearly(
    monkeypatch: pytest.MonkeyPatch,
    database_url: str,
    message: str,
) -> None:
    monkeypatch.setenv("DATABASE_URL", database_url)

    with pytest.raises(RuntimeError, match=message):
        _required_config("get_database_engine")()


def test_SET6_phase1_model_configuration_remains_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Phase 2 configuration work retains the Phase 1 OpenAI model path."""
    sentinel = object()
    captured: dict[str, object] = {}

    def fake_init(model_name: str, **kwargs: object) -> object:
        captured["model_name"] = model_name
        captured.update(kwargs)
        return sentinel

    monkeypatch.setenv("OPENAI_API_KEY", "test-placeholder")
    monkeypatch.setenv("MODEL", "openai:gpt-4o-mini")
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "6")
    monkeypatch.setattr(config, "init_chat_model", fake_init)

    assert config.get_model() is sentinel
    assert captured.get("model_name") == "openai:gpt-4o-mini"
