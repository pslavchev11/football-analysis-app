"""Cache, budgets and the TTL policy. Offline: a fake clock, no network, a temp SQLite file."""

import threading
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from scoutiq.live import db, policy
from scoutiq.live.budget import Budget
from scoutiq.live.cache import BudgetExhausted, FetchError, HttpCache
from scoutiq.live.models import LiveMatch, TeamSide
from scoutiq.live.providers.openligadb import OpenLigaDBProvider


class Clock:
    def __init__(self, now: float = 1_800_000_000.0):
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def cache(clock):
    return HttpCache(Budget(clock), clock)


class Fetch:
    def __init__(self, body: bytes = b"{}", fail: bool = False):
        self.body, self.fail, self.calls = body, fail, 0

    def __call__(self) -> bytes:
        self.calls += 1
        if self.fail:
            raise FetchError("down")
        return self.body


def test_cache_serves_within_ttl_and_refetches_after(cache, clock):
    fetch = Fetch(b"one")
    assert cache.get_or_fetch("openligadb", "u", 60, fetch).body == b"one"
    clock.now += 59
    fetch.body = b"two"
    assert cache.get_or_fetch("openligadb", "u", 60, fetch).body == b"one"
    assert fetch.calls == 1
    clock.now += 2
    fresh = cache.get_or_fetch("openligadb", "u", 60, fetch)
    assert (fresh.body, fresh.stale, fetch.calls) == (b"two", False, 2)


def test_cache_returns_stale_body_when_fetch_fails(cache, clock):
    cache.get_or_fetch("openligadb", "u", 60, Fetch(b"old"))
    clock.now += 120
    result = cache.get_or_fetch("openligadb", "u", 60, Fetch(fail=True))
    assert (result.body, result.stale) == (b"old", True)
    assert result.fetched_at == clock.now - 120  # the age of the data, not of the failed attempt


def test_cache_raises_when_nothing_is_cached(cache):
    with pytest.raises(FetchError):
        cache.get_or_fetch("openligadb", "u", 60, Fetch(fail=True))


def test_cache_ttl_none_is_permanent_and_callable_ttl_sees_the_entry(cache, clock):
    fetch = Fetch(b"final")
    cache.get_or_fetch("openligadb", "u", None, fetch)
    clock.now += 10 * 365 * 86400
    assert cache.get_or_fetch("openligadb", "u", None, fetch).body == b"final"
    assert fetch.calls == 1
    seen = []
    cache.get_or_fetch("openligadb", "u", lambda cached: seen.append(cached.body) or 0, fetch)
    assert seen == [b"final"] and fetch.calls == 2


def test_football_data_ninth_request_in_a_minute_is_refused(clock):
    budget = Budget(clock)
    assert all(budget.try_acquire("football_data") for _ in range(8))
    assert not budget.try_acquire("football_data")
    assert budget.usage("football_data") == {"used": 8, "limit": 8, "window": "minute"}
    clock.now += 61
    assert budget.try_acquire("football_data")


def test_api_football_ninety_first_request_in_a_day_is_refused(clock):
    budget = Budget(clock)
    for _ in range(90):
        assert budget.try_acquire("api_football")
        clock.now += 10  # stay under the per-minute limit; 90 requests take 15 minutes
    assert not budget.try_acquire("api_football")
    assert budget.usage("api_football") == {"used": 90, "limit": 90, "window": "day"}
    clock.now += 86400
    assert budget.try_acquire("api_football")


def test_exhausted_budget_serves_stale_and_spends_nothing(cache, clock):
    cache.get_or_fetch("football_data", "u", 60, Fetch(b"old"))
    clock.now += 61  # the entry is due for a refresh
    for _ in range(8):
        assert cache.budget.try_acquire("football_data")
    fetch = Fetch(b"new")
    result = cache.get_or_fetch("football_data", "u", 60, fetch)
    assert (result.body, result.stale, fetch.calls) == (b"old", True, 0)
    with pytest.raises(BudgetExhausted):
        cache.get_or_fetch("football_data", "other", 60, fetch)


def _provider(handler, clock):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OpenLigaDBProvider(client, HttpCache(Budget(clock), clock), clock)


def test_429_with_retry_after_blocks_the_provider_for_that_long(clock):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if len(calls) == 1:
            return httpx.Response(429, headers={"Retry-After": "30"})
        return httpx.Response(200, json=[])

    provider = _provider(handler, clock)
    with pytest.raises(FetchError):
        provider.fetch_json("/x", 60)
    assert provider.cache.budget.blocked_until("openligadb") == clock.now + 30
    clock.now += 29
    with pytest.raises(BudgetExhausted):
        provider.fetch_json("/x", 60)
    assert len(calls) == 1  # blocked: the network was not touched
    clock.now += 2
    assert provider.fetch_json("/x", 60)[0] == []


def test_429_without_retry_after_blocks_for_the_default(clock):
    provider = _provider(lambda request: httpx.Response(429), clock)
    with pytest.raises(FetchError):
        provider.fetch_json("/x", 60)
    assert provider.cache.budget.blocked_until("openligadb") == clock.now + 60


def test_invalid_json_is_not_cached(clock):
    bodies = [b'[{"matchID": 1', b"[]"]
    provider = _provider(lambda request: httpx.Response(200, content=bodies.pop(0)), clock)
    with pytest.raises(FetchError, match="not valid JSON"):
        provider.fetch_json("/x", 600)
    assert provider.fetch_json("/x", 600)[0] == []  # the truncated body was not kept for 10 minutes


def test_each_thread_gets_its_own_connection():
    """A shared sqlite3 connection raises when a FastAPI worker thread uses it."""
    main = db.connect()
    seen = []

    def work():
        conn = db.connect()
        conn.execute("INSERT INTO request_log (provider, ts) VALUES ('t', 1)")
        seen.append(conn)
        db.close()

    thread = threading.Thread(target=work)
    thread.start()
    thread.join()
    assert seen and seen[0] is not main
    assert main.execute("SELECT count(*) FROM request_log WHERE provider = 't'").fetchone()[0] == 1
    assert main.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


NOW = datetime(2026, 11, 21, 15, 0, tzinfo=UTC)


def _match(status, kickoff, fetched_at=NOW):
    return LiveMatch(provider="x", match_id="1", competition="c", kickoff_utc=kickoff, status=status,
                     minute_label=None, home=TeamSide(name="a"), away=TeamSide(name="b"),
                     has_incidents=False, delayed=False, fetched_at=fetched_at)


def test_list_ttl():
    day_end = NOW + timedelta(hours=9)
    later = _match("SCHEDULED", NOW + timedelta(hours=3))
    assert policy.list_ttl("openligadb", [later], day_end, NOW) == 600
    assert policy.list_ttl("openligadb", [], day_end, NOW) == 600
    assert policy.list_ttl("openligadb", [later, _match("LIVE", NOW)], day_end, NOW) == 60
    assert policy.list_ttl("openligadb", [_match("HT", NOW)], day_end, NOW) == 60
    assert policy.list_ttl("api_football", [_match("LIVE", NOW)], day_end, NOW) == 900
    soon = _match("SCHEDULED", NOW + timedelta(minutes=14))
    assert policy.list_ttl("openligadb", [soon], day_end, NOW) == 60
    yesterday = [_match("FT", NOW - timedelta(days=1))]
    assert policy.list_ttl("openligadb", yesterday, NOW - timedelta(hours=10), NOW) == 86400
    # a past day with a match that never got its result is still worth another look
    assert policy.list_ttl("openligadb", [_match("UNKNOWN", NOW - timedelta(days=1))],
                           NOW - timedelta(hours=10), NOW) == 600


def test_match_ttl():
    assert policy.match_ttl("openligadb", _match("LIVE", NOW), NOW) == 30
    assert policy.match_ttl("football_data", _match("HT", NOW), NOW) == 60
    assert policy.match_ttl("api_football", _match("LIVE", NOW), NOW) == 900
    assert policy.match_ttl("openligadb", _match("SCHEDULED", NOW + timedelta(days=2)), NOW) == 600
    # finished is not final: read on the day, it is refetched a day later...
    kickoff = NOW - timedelta(hours=3)
    assert policy.match_ttl("openligadb", _match("FT", kickoff), NOW) == 86400
    # ...and only a reading taken more than a day after kick-off is kept for good
    settled = _match("FT", kickoff, fetched_at=NOW + timedelta(days=2))
    assert policy.match_ttl("openligadb", settled, NOW + timedelta(days=30)) is None
