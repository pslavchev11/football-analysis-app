"""Hard request budgets per provider, counted in SQLite so they survive a restart.

A free key that is exhausted (or banned for hammering) is worse than a slightly older score, so
the cache asks here before every network call and serves stale data when the answer is no.
"""

import time
from collections.abc import Callable

from . import db

DAY = 86400
# provider -> [(requests, window in seconds)]; the last entry is the one shown in the UI
LIMITS: dict[str, list[tuple[int, int]]] = {
    "football_data": [(8, 60)],  # the free limit is 10 a minute; keep headroom
    "api_football": [(8, 60), (90, DAY)],  # 100 a day on the free plan
    "openligadb": [(20, 60)],  # no published limit; be polite
    "espn": [(10, 60)],
}
DEFAULT_BLOCK_SECONDS = 60


class Budget:
    def __init__(self, clock: Callable[[], float] = time.time):
        self._clock = clock

    def blocked_until(self, provider: str) -> float | None:
        row = db.connect().execute(
            "SELECT until FROM provider_block WHERE provider = ?", [provider]).fetchone()
        return row[0] if row and row[0] > self._clock() else None

    def _used(self, provider: str, window: int) -> int:
        return db.connect().execute(
            "SELECT count(*) FROM request_log WHERE provider = ? AND ts > ?",
            [provider, self._clock() - window]).fetchone()[0]

    def try_acquire(self, provider: str) -> bool:
        """Count one request against the provider's budget. False (and nothing counted) when the
        provider is blocked or one of its windows is full."""
        conn = db.connect()
        now = self._clock()
        conn.execute("BEGIN IMMEDIATE")  # check and insert as one step across threads
        try:
            if self.blocked_until(provider) is not None:
                return False
            if any(self._used(provider, window) >= limit for limit, window in LIMITS.get(provider, [])):
                return False
            conn.execute("INSERT INTO request_log (provider, ts) VALUES (?, ?)", [provider, now])
            conn.execute("DELETE FROM request_log WHERE ts < ?", [now - DAY])
            return True
        finally:
            conn.execute("COMMIT")

    def block(self, provider: str, seconds: float | None = None) -> None:
        """Stop calling a provider for a while (it answered 429 or sent ``Retry-After``)."""
        until = self._clock() + (seconds if seconds and seconds > 0 else DEFAULT_BLOCK_SECONDS)
        db.connect().execute(
            "INSERT INTO provider_block (provider, until) VALUES (?, ?) "
            "ON CONFLICT (provider) DO UPDATE SET until = max(until, excluded.until)", [provider, until])

    def usage(self, provider: str) -> dict | None:
        """``{"used", "limit", "window"}`` for the provider's longest window; None when unlimited."""
        limits = LIMITS.get(provider)
        if not limits:
            return None
        limit, window = limits[-1]
        return {"used": self._used(provider, window), "limit": limit,
                "window": "day" if window == DAY else "minute"}
