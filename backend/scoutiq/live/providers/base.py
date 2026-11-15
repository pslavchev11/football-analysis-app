"""The provider interface, and the shared plumbing of the ones that use the network."""

import json
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Protocol

import httpx

from .. import policy
from ..cache import Cached, FetchError, HttpCache, RateLimited, Ttl
from ..models import LiveMatch

log = logging.getLogger("scoutiq.live")

CAPABILITIES = frozenset({"fixtures", "live_scores", "incidents", "lineups", "positional"})
USER_AGENT = "ScoutIQ/0.1 (local match centre)"


class ProviderError(Exception):
    """A provider answered, but not with something we can use. The message is shown to the user."""


class MatchNotFound(LookupError):
    pass


class NotFound(FetchError):
    """HTTP 404: the provider has no such resource."""


class Provider(Protocol):
    name: str
    label: str
    needs_key: bool
    delayed: bool
    capabilities: frozenset[str]

    def enabled(self) -> bool: ...
    def note(self) -> str | None: ...
    def list_matches(self, start_utc: datetime, end_utc: datetime) -> list[LiveMatch]: ...
    def get_match(self, match_id: str) -> LiveMatch: ...


def utc(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, UTC)


def parse_utc(value: Any) -> datetime | None:
    """An ISO timestamp as an aware UTC datetime; None for anything else (unconfirmed kick-offs)."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def as_int(value: Any) -> int | None:
    """Scores arrive as ints, numeric strings or null depending on the feed."""
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class NetworkProvider:
    """Base for HTTP providers: cached, budgeted GETs and a parser that cannot take the page down.

    Built with an ``httpx.Client`` so tests can inject ``httpx.MockTransport``.
    """

    name = ""
    label = ""
    needs_key = False
    delayed = False
    capabilities: frozenset[str] = frozenset()
    base_url = ""

    def __init__(self, client: httpx.Client, cache: HttpCache, clock: Callable[[], float] = time.time):
        self.client = client
        self.cache = cache
        self.clock = clock
        self.degraded: str | None = None  # set when a response did not look as documented

    def enabled(self) -> bool:
        return True

    def note(self) -> str | None:
        return self.degraded

    def headers(self) -> dict[str, str]:
        return {}

    def now(self) -> datetime:
        return utc(self.clock())

    def _download(self, url: str) -> bytes:
        try:
            response = self.client.get(url, headers={"User-Agent": USER_AGENT, **self.headers()})
        except httpx.HTTPError:
            # Not chained and not echoed: the exception text can carry request details.
            raise FetchError(f"{self.label} could not be reached") from None
        retry_after = _retry_after(response.headers.get("Retry-After"))
        if response.status_code == 429 or (retry_after is not None and response.status_code >= 400):
            raise RateLimited(retry_after)
        if response.status_code == 404:
            raise NotFound(f"{self.label} has nothing at that address")
        if response.status_code >= 400:
            raise FetchError(f"{self.label} answered with HTTP {response.status_code}")
        try:
            json.loads(response.content)
        except ValueError:
            # Checked before caching: a truncated body must not be served for the next ten minutes.
            raise FetchError(f"{self.label} sent a response that is not valid JSON") from None
        return response.content

    def fetch_json(self, path: str, ttl: Ttl) -> tuple[Any, Cached]:
        url = self.base_url + path
        cached = self.cache.get_or_fetch(self.name, url, ttl, lambda: self._download(url))
        try:
            return json.loads(cached.body), cached
        except ValueError:
            raise ProviderError(f"{self.label} sent a response that is not valid JSON") from None

    def expect_list(self, raw: Any) -> list:
        if not isinstance(raw, list):
            self.degraded = "The response did not look as documented."
            raise ProviderError(f"{self.label} sent a response in an unexpected shape")
        return raw

    def list_ttl(self, parse: Callable[[Any, Cached], list[LiveMatch]], end_utc: datetime) -> Ttl:
        """A TTL that follows what the cached list contains (``parse`` maps the decoded body)."""
        def ttl(cached: Cached) -> float | None:
            try:
                matches = parse(json.loads(cached.body), cached)
            except Exception:  # noqa: BLE001 - an unreadable cache entry is simply due for a refresh
                return 0
            return policy.list_ttl(self.name, matches, end_utc, self.now())
        return ttl

    def match_ttl(self, parse: Callable[[Any, Cached], LiveMatch]) -> Ttl:
        def ttl(cached: Cached) -> float | None:
            try:
                match = parse(json.loads(cached.body), cached)
            except Exception:  # noqa: BLE001
                return 0
            return policy.match_ttl(self.name, match, self.now())
        return ttl

    def map_all(self, raw_matches: Any, mapper: Callable[[Any], LiveMatch | None]) -> list[LiveMatch]:
        """Map each raw match on its own: one malformed entry is logged and skipped, not fatal."""
        self.expect_list(raw_matches)
        matches = []
        for raw in raw_matches:
            try:
                match = mapper(raw)
            except Exception:  # noqa: BLE001 - any schema surprise; the type does not matter
                log.warning("%s: skipped a match that could not be parsed", self.name, exc_info=True)
                self.degraded = "Some matches could not be read; the response did not look as documented."
                continue
            if match is not None:
                matches.append(match)
        return matches


def _retry_after(value: str | None) -> float | None:
    try:
        return float(value) if value else None
    except ValueError:
        return None  # the HTTP-date form: fall back to the default block


def in_range(match: LiveMatch, start_utc: datetime, end_utc: datetime, *, keep_unscheduled: bool) -> bool:
    """Kick-off inside ``[start, end)``. Providers that only take dates return more than was asked.

    ``keep_unscheduled`` keeps a fixture with no confirmed time when the provider itself filed it
    under the requested day; the UI lists those last, as "TBC".
    """
    if match.kickoff_utc is None:
        return keep_unscheduled
    return start_utc <= match.kickoff_utc < end_utc
