"""Deterministic analytics over the event store. Everything here reads through ``scope.prelude``."""


def clear_caches() -> None:
    """Forget everything computed from the Parquet store (call after an ingest)."""
    from . import baseline, players

    baseline.clear()
    players.clear()
