"""Competition baseline: what "average" means for each team metric in a competition-season.

The focus team is part of its own baseline. That is deliberate (and fine with 20+ teams): a
leave-one-out baseline would give every team a different average and change every number shown.

The cache key includes ``max_period``: first halves have systematically different rates, so a
halftime comparison needs a first-half baseline.
"""

import math
from bisect import bisect_right
from dataclasses import dataclass, field

from .. import store
from .scope import competition_scope
from .team import METRIC_KEYS, team_metrics

MIN_MATCHES = 3  # a team needs this many matches to count towards the baseline
MIN_TEAMS = 8

SINGLE_TEAM_REASON = ("This dataset covers one club's matches only, so there is no league average "
                      "to compare against.")


@dataclass(frozen=True)
class MetricStats:
    mean: float
    sd: float  # population standard deviation
    values: tuple[float, ...]  # ascending


@dataclass(frozen=True)
class Baseline:
    valid: bool
    n_teams: int
    reason: str | None = None
    stats: dict[str, MetricStats] = field(default_factory=dict)

    def _stats(self, key: str) -> MetricStats | None:
        return self.stats.get(key) if self.valid else None

    def mean(self, key: str) -> float | None:
        s = self._stats(key)
        return s.mean if s else None

    def sd(self, key: str) -> float | None:
        s = self._stats(key)
        return s.sd if s else None

    def z(self, key: str, value: float | None) -> float | None:
        s = self._stats(key)
        if s is None or value is None or s.sd == 0:
            return None
        return (value - s.mean) / s.sd

    def rank(self, key: str, value: float | None) -> int | None:
        """1 = highest value among the baseline teams (ties share the better rank)."""
        s = self._stats(key)
        if s is None or value is None:
            return None
        return len(s.values) - bisect_right(s.values, value + 1e-9) + 1

    def of(self, key: str) -> int | None:
        s = self._stats(key)
        return len(s.values) if s else None


def from_team_rows(rows: list[dict], *, min_teams: int = MIN_TEAMS) -> Baseline:
    """Build a baseline from team metric rows (already filtered to eligible teams)."""
    if len(rows) < min_teams:
        return Baseline(False, len(rows),
                        f"Only {len(rows)} teams have {MIN_MATCHES} or more matches here, too few for "
                        "a meaningful average.")
    stats = {}
    for key in METRIC_KEYS:
        values = sorted(r[key] for r in rows if r.get(key) is not None)
        if not values:
            continue
        mean = sum(values) / len(values)
        sd = math.sqrt(sum((v - mean) ** 2 for v in values) / len(values))
        stats[key] = MetricStats(mean, sd, tuple(values))
    return Baseline(True, len(rows), None, stats)


_cache: dict[tuple[int, int, int], Baseline] = {}


def get_baseline(cid: int, sid: int, max_period: int = 4) -> Baseline:
    key = (cid, sid, max_period)
    if key not in _cache:
        _cache[key] = _compute(cid, sid, max_period)
    return _cache[key]


def _compute(cid: int, sid: int, max_period: int) -> Baseline:
    rows = store.fetch_dicts(
        "SELECT coverage, n_teams FROM competitions WHERE competition_id = ? AND season_id = ?", [cid, sid])
    if not rows:
        raise LookupError(f"Competition-season ({cid}, {sid}) is not ingested")
    if rows[0]["coverage"] == "single_team":
        # Every other team's "profile" would be its one or two matches against the focus club.
        return Baseline(False, 0, SINGLE_TEAM_REASON)
    metrics = team_metrics(competition_scope(cid, sid, max_period))
    return from_team_rows([m for m in metrics.values() if m["matches"] >= MIN_MATCHES])


def clear() -> None:
    _cache.clear()
