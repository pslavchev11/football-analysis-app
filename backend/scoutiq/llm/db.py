"""The model layer's tables in ``data/app.db``, and the ``sqlite-vec`` extension.

The connection itself is the app's per-thread SQLite connection (``live/db.py``: WAL, autocommit,
never shared between threads). This module adds its own tables to it and loads the vector
extension once per connection.

Some Python builds (the system Python on macOS, for one) are compiled without extension loading.
``has_vec()`` says which path is active; the playbook then keeps its vectors in a plain table and
ranks them in Python, which is instant for a few hundred notes.
"""

import logging
import sqlite3
import threading
import time

from ..live import db as app_db

log = logging.getLogger(__name__)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS llm_report (
    cache_key TEXT PRIMARY KEY, team_id INT, created_at REAL, model TEXT, prompt_version TEXT,
    payload TEXT);
CREATE TABLE IF NOT EXISTS llm_log (
    id INTEGER PRIMARY KEY, created_at REAL, kind TEXT, cache_key TEXT, section TEXT, attempt INT,
    system TEXT, user TEXT, output TEXT, errors TEXT, seconds REAL);
CREATE INDEX IF NOT EXISTS llm_log_cache_key ON llm_log (cache_key);
CREATE TABLE IF NOT EXISTS llm_feedback (
    id INTEGER PRIMARY KEY, created_at REAL, cache_key TEXT, section TEXT, line_index INT,
    rating INT, comment TEXT);
CREATE TABLE IF NOT EXISTS playbook_note (
    note_id TEXT PRIMARY KEY, title TEXT, applies_to TEXT, body TEXT, sha TEXT);
CREATE TABLE IF NOT EXISTS playbook_meta (key TEXT PRIMARY KEY, value TEXT);
"""

_local = threading.local()
_announced = False


def _load_vec(conn: sqlite3.Connection) -> bool:
    global _announced
    loaded = False
    if hasattr(conn, "enable_load_extension"):
        try:
            import sqlite_vec

            conn.enable_load_extension(True)
            sqlite_vec.load(conn)
            conn.enable_load_extension(False)
            loaded = True
        except (ImportError, sqlite3.Error) as exc:
            log.warning("sqlite-vec could not be loaded (%s)", exc)
    if not _announced:
        _announced = True
        log.info("Playbook vectors: %s", "sqlite-vec" if loaded else
                 "plain table ranked in Python (this Python cannot load SQLite extensions)")
    return loaded


def connect() -> sqlite3.Connection:
    """This thread's app connection with the model tables present."""
    conn = app_db.connect()
    if getattr(_local, "conn", None) is not conn:  # a new connection (first use, or a new data dir)
        conn.executescript(_SCHEMA)
        _local.vec = _load_vec(conn)
        _local.conn = conn
    return conn


def has_vec() -> bool:
    """Whether this thread's connection has ``sqlite-vec`` loaded."""
    connect()
    return _local.vec


def log_call(kind: str, cache_key: str | None, section: str | None, attempt: int, messages: list[dict],
             output: str, errors: list[str], seconds: float) -> None:
    """One row per model call: the prompt, what came back and why it was rejected, if it was.
    Together with ``llm_feedback`` this is the raw material for improving prompts later."""
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    user = "\n\n".join(f"[{m['role']}] {m['content']}" for m in messages if m["role"] != "system")
    connect().execute(
        "INSERT INTO llm_log (created_at, kind, cache_key, section, attempt, system, user, output, "
        "errors, seconds) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (time.time(), kind, cache_key, section, attempt, system, user, output, "\n".join(errors), seconds))
