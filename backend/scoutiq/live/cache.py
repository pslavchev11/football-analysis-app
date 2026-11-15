"""HTTP response cache in SQLite, with the stale fallback that keeps a dead provider on screen."""

import time
from collections.abc import Callable
from dataclasses import dataclass

from . import db
from .budget import Budget


class FetchError(Exception):
    """A provider could not be read."""


class RateLimited(FetchError):
    def __init__(self, retry_after: float | None = None):
        super().__init__("The provider asked us to slow down")
        self.retry_after = retry_after


class BudgetExhausted(FetchError):
    pass


@dataclass(frozen=True)
class Cached:
    body: bytes
    fetched_at: float
    stale: bool = False  # True when a refresh was due but could not be done


# Seconds, None for "never refetch", or a function of the cached entry: the right TTL depends on
# what is in it (a list with a live match goes stale in a minute, a finished one in a day).
Ttl = float | None | Callable[[Cached], float | None]


class HttpCache:
    def __init__(self, budget: Budget, clock: Callable[[], float] = time.time):
        self.budget = budget
        self._clock = clock

    def peek(self, provider: str, url: str) -> Cached | None:
        row = db.connect().execute(
            "SELECT body, fetched_at FROM http_cache WHERE provider = ? AND url = ?",
            [provider, url]).fetchone()
        return Cached(bytes(row[0]), row[1]) if row else None

    def get_or_fetch(self, provider: str, url: str, ttl: Ttl, fetch: Callable[[], bytes]) -> Cached:
        """The cached body while it is younger than ``ttl``; otherwise a fresh one.

        When the budget is spent or ``fetch`` raises, the old body comes back flagged ``stale``.
        It only raises when there is nothing cached at all.
        """
        cached = self.peek(provider, url)
        if cached is not None:
            limit = ttl(cached) if callable(ttl) else ttl
            if limit is None or self._clock() - cached.fetched_at < limit:
                return cached
        try:
            if not self.budget.try_acquire(provider):
                raise BudgetExhausted(f"The request budget for {provider} is used up; try again shortly")
            body = fetch()
        except Exception as exc:
            if isinstance(exc, RateLimited):
                self.budget.block(provider, exc.retry_after)
            if cached is not None:
                return Cached(cached.body, cached.fetched_at, stale=True)
            raise
        now = self._clock()
        db.connect().execute(
            "INSERT OR REPLACE INTO http_cache (provider, url, fetched_at, status, body) "
            "VALUES (?, ?, ?, 200, ?)", [provider, url, now, body])
        return Cached(body, now)
