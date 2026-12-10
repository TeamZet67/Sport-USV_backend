"""Database engine, session factory and the request-scoped session."""

import asyncio
from collections.abc import AsyncIterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

_settings = get_settings()

engine = create_engine(
    _settings.database_url,
    pool_pre_ping=True,
    pool_size=_settings.db_pool_size,
    max_overflow=_settings.db_max_overflow,
    pool_timeout=_settings.db_pool_timeout_seconds,
)

SessionLocal = sessionmaker(
    bind=engine, autoflush=False, expire_on_commit=False
)

# At most one open request session per pooled connection (KAN-57).
_session_slots = asyncio.Semaphore(
    _settings.db_pool_size + _settings.db_max_overflow
)


class Base(DeclarativeBase):
    """Base class for the ORM models.

    The schema is managed by the SQL scripts in ``init/``, so tables are
    never created from code.
    """


async def get_db() -> AsyncIterator[Session]:
    """Yield a database session and close it after the request.

    Sync endpoints, sync dependencies and response validation all run in
    the AnyIO threadpool, and a session keeps its connection from the first
    query until it is closed. Without a limit, a burst of requests checked
    out every connection and then waited for a thread, while the threads
    waited for a connection: the API hung until the pool timeout (KAN-57).

    Requests therefore wait here, on the event loop and without holding a
    thread, until a connection is guaranteed; the session is closed on the
    event loop as soon as the response is ready.
    """
    async with _session_slots:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
