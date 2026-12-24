"""SQLAlchemy metadata and deterministic session lifecycle for Feature 6."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from copilot.config import get_database_engine


class Base(DeclarativeBase):
    """Base class for database-backed ticket and refund records."""


def get_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    """Return a session factory; engine creation remains lazy until called."""
    bound_engine = engine if engine is not None else get_database_engine()
    return sessionmaker(bind=bound_engine, expire_on_commit=False, autoflush=False)


@contextmanager
def session_scope(factory: sessionmaker[Session] | None = None) -> Iterator[Session]:
    """Commit a successful unit of work, roll back failures, and always close."""
    session = (factory if factory is not None else get_session_factory())()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()
