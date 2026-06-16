"""
Shared Postgres connection pool (Fix 1: connection pooling).

Thay vì mỗi DB operation tạo 1 connection mới và đóng ngay (cực kỳ tốn kém),
module này duy trì 1 pool chia sẻ toàn process.

Usage:
    from app.core.db import get_conn

    with get_conn() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT ...")

Environment variables:
    ABOARD_DATABASE_URL        — Postgres DSN (required)
    ABOARD_DB_POOL_MIN         — minimum live connections (default 1)
    ABOARD_DB_POOL_MAX         — maximum connections (default 10)
    ABOARD_DB_POOL_TIMEOUT     — seconds to wait for a free slot (default 30)
    ABOARD_DB_POOL_MAX_WAITING — max requests waiting in queue (default 20)
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from os import getenv
from threading import Lock

logger = logging.getLogger("aboard.db")

_pool = None
_pool_lock = Lock()


def _build_pool():
    database_url = getenv("ABOARD_DATABASE_URL")
    if not database_url:
        raise RuntimeError("ABOARD_DATABASE_URL is required for Postgres pool")
    try:
        from psycopg_pool import ConnectionPool
        from psycopg.rows import dict_row
    except ImportError as exc:
        raise RuntimeError(
            "psycopg-pool is required: pip install 'psycopg[pool,binary]' psycopg-pool"
        ) from exc

    min_size = int(getenv("ABOARD_DB_POOL_MIN", "1"))
    max_size = int(getenv("ABOARD_DB_POOL_MAX", "10"))
    timeout = float(getenv("ABOARD_DB_POOL_TIMEOUT", "30"))
    max_waiting = int(getenv("ABOARD_DB_POOL_MAX_WAITING", "20"))

    pool = ConnectionPool(
        conninfo=database_url,
        kwargs={"row_factory": dict_row},
        min_size=min_size,
        max_size=max_size,
        timeout=timeout,
        max_waiting=max_waiting,
        open=True,
    )
    logger.info(
        "Postgres pool created: min=%d max=%d timeout=%.1fs", min_size, max_size, timeout
    )
    return pool


def get_pool():
    """Return the singleton ConnectionPool, creating it on first call."""
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = _build_pool()
    return _pool


@contextmanager
def get_conn():
    """
    Context-manager that borrows a connection from the pool and returns it on exit.

    Example:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
    """
    pool = get_pool()
    with pool.connection() as conn:
        yield conn


def close_pool() -> None:
    """Gracefully close the pool (call on app shutdown)."""
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None
            logger.info("Postgres pool closed")
