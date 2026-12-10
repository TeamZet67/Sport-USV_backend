"""Tests for the database engine configuration."""

import anyio.to_thread

from app.database import engine


def test_pool_holds_a_connection_for_every_worker_thread() -> None:
    """The pool must not be smaller than the threadpool (KAN-57).

    Sync endpoints and ``get_db`` run in AnyIO's threadpool. With fewer
    connections than threads, a burst of requests deadlocks: every thread
    waits for a connection that only another blocked thread can release.
    """

    async def thread_limit() -> float:
        return anyio.to_thread.current_default_thread_limiter().total_tokens

    capacity = engine.pool.size() + engine.pool._max_overflow  # noqa: SLF001
    assert capacity >= anyio.run(thread_limit)
