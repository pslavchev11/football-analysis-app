"""SQLite for the app's own state, at ``config.APP_DB``.

FastAPI runs sync handlers in a thread pool and a ``sqlite3`` connection may only be used by the
thread that created it, so there is one connection per thread. WAL lets those threads (and the
SSE stream) read while one of them writes.
"""

import sqlite3
import threading

from .. import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS http_cache (
    provider TEXT NOT NULL, url TEXT NOT NULL, fetched_at REAL NOT NULL, status INT NOT NULL,
    body BLOB NOT NULL, PRIMARY KEY (provider, url));
CREATE TABLE IF NOT EXISTS request_log (provider TEXT NOT NULL, ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS request_log_provider_ts ON request_log (provider, ts);
CREATE TABLE IF NOT EXISTS provider_block (provider TEXT PRIMARY KEY, until REAL NOT NULL);
CREATE TABLE IF NOT EXISTS replay_session (
    session_id TEXT PRIMARY KEY, match_id INT NOT NULL, started_at REAL NOT NULL, speed REAL NOT NULL);
"""

_local = threading.local()


def connect() -> sqlite3.Connection:
    """This thread's connection, in autocommit mode."""
    path = str(config.APP_DB)
    conn = getattr(_local, "conn", None)
    if conn is not None and _local.path == path:
        return conn
    close()
    config.APP_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(_SCHEMA)
    _local.conn, _local.path = conn, path
    return conn


def close() -> None:
    """Close this thread's connection (tests that swap the data dir need this)."""
    conn = getattr(_local, "conn", None)
    if conn is not None:
        conn.close()
        _local.conn = None
