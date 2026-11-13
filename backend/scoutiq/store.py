"""DuckDB access. Parquet is the store; DuckDB only reads it.

The connection is in-memory on purpose: DuckDB takes an exclusive lock on a database file,
so a file-backed API would block the ingest (and vice versa). Views over Parquet let both
run at the same time.
"""

import threading

import duckdb
import pyarrow as pa

from . import config
from .ingest.schema import (
    COMPETITION_SCHEMA,
    EVENT_SCHEMA,
    LINEUP_SCHEMA,
    MATCH_SCHEMA,
    PARTITION_FIELDS,
)

_PARTITIONED = {"events": EVENT_SCHEMA, "matches": MATCH_SCHEMA, "lineups": LINEUP_SCHEMA}

_lock = threading.Lock()
_conn: duckdb.DuckDBPyConnection | None = None


def _sql_str(path) -> str:
    return "'" + str(path).replace("\\", "/").replace("'", "''") + "'"


def _replace(conn: duckdb.DuckDBPyConnection, name: str, *, select: str | None, empty: pa.Schema) -> None:
    """Point ``name`` at a Parquet view, or at an empty typed table when there is no data.

    ``read_parquet`` raises on a glob that matches nothing, so a fresh clone needs the fallback.
    """
    for kind in ("VIEW", "TABLE"):
        try:
            conn.execute(f"DROP {kind} IF EXISTS {name}")
        except duckdb.CatalogException:
            pass  # exists as the other kind
    if select is not None:
        conn.execute(f"CREATE VIEW {name} AS {select}")
    else:
        conn.register("_empty_src", empty.empty_table())
        conn.execute(f"CREATE TABLE {name} AS SELECT * FROM _empty_src")
        conn.unregister("_empty_src")


def _refresh(conn: duckdb.DuckDBPyConnection) -> None:
    root = config.PARQUET_DIR
    for name, schema in _PARTITIONED.items():
        has_files = any((root / name).glob("competition_id=*/season_id=*/*.parquet"))
        glob = root / name / "competition_id=*" / "season_id=*" / "*.parquet"
        select = (f"SELECT * FROM read_parquet({_sql_str(glob)}, hive_partitioning=true, union_by_name=true)"
                  if has_files else None)
        with_partitions = pa.schema(list(schema) + [pa.field(n, t) for n, t in PARTITION_FIELDS])
        _replace(conn, name, select=select, empty=with_partitions)
    comp = root / "competitions.parquet"
    _replace(conn, "competitions",
             select=f"SELECT * FROM read_parquet({_sql_str(comp)})" if comp.exists() else None,
             empty=COMPETITION_SCHEMA)


def get_connection() -> duckdb.DuckDBPyConnection:
    """The process-wide connection. Do not query it directly from request handlers; use ``cursor()``."""
    global _conn
    with _lock:
        if _conn is None:
            _conn = duckdb.connect(":memory:")
            _refresh(_conn)
        return _conn


def refresh_views() -> None:
    """Re-point the views at whatever is on disk now (call after an ingest)."""
    conn = get_connection()
    with _lock:
        _refresh(conn)


def cursor() -> duckdb.DuckDBPyConnection:
    """A cursor for one unit of work. Every request handler must use its own."""
    return get_connection().cursor()


def fetch_dicts(sql: str, params: list | None = None) -> list[dict]:
    cur = cursor()
    try:
        cur.execute(sql, params or [])
        columns = [d[0] for d in cur.description]
        return [dict(zip(columns, row, strict=True)) for row in cur.fetchall()]
    finally:
        cur.close()


def data_ready() -> bool:
    return fetch_dicts("SELECT count(*) AS n FROM competitions")[0]["n"] > 0
