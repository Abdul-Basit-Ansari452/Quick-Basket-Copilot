"""Environment-driven Alembic setup with no import-time database connection."""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from copilot.config import get_database_engine
from copilot.db import Base
from copilot import models  # noqa: F401 - registers ORM tables on Base.metadata


config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    """Read an explicitly supplied migration URL or the validated project setting."""
    configured = config.get_main_option("sqlalchemy.url").strip()
    if configured:
        return configured
    return str(get_database_engine().url)


def run_migrations_offline() -> None:
    """Render migration SQL without opening a database connection."""
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Apply migrations only when an explicit Alembic command is run."""
    if config.get_main_option("sqlalchemy.url").strip():
        connectable = engine_from_config(
            {"sqlalchemy.url": _database_url()},
            prefix="sqlalchemy.",
            poolclass=pool.NullPool,
        )
    else:
        connectable = get_database_engine()
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
