"""The provider registry and the calls the API makes on it.

One failing provider never fails a call: ``list_matches`` collects per provider and reports what
went wrong next to what worked. The TTL policy the providers apply is in ``policy``.
"""

import logging
from datetime import datetime

import httpx

from .budget import Budget
from .cache import FetchError, HttpCache
from .models import LiveMatch
from .providers.api_football import ApiFootballProvider
from .providers.base import MatchNotFound, Provider, ProviderError
from .providers.espn import EspnProvider
from .providers.football_data import FootballDataProvider
from .providers.openligadb import OpenLigaDBProvider
from .providers.replay import ReplayProvider

log = logging.getLogger("scoutiq.live")

TIMEOUT = httpx.Timeout(10.0, connect=5.0)


class Registry:
    def __init__(self, client: httpx.Client | None = None):
        self.budget = Budget()
        self.cache = HttpCache(self.budget)
        self.client = client or httpx.Client(timeout=TIMEOUT, follow_redirects=True)
        self.replay = ReplayProvider()
        network = (OpenLigaDBProvider, FootballDataProvider, ApiFootballProvider, EspnProvider)
        self.providers: dict[str, Provider] = {"replay": self.replay}
        self.providers |= {cls.name: cls(self.client, self.cache) for cls in network}

    def get(self, name: str) -> Provider:
        provider = self.providers.get(name)
        if provider is None:
            raise MatchNotFound(f"There is no provider called {name}")
        return provider

    def describe(self) -> list[dict]:
        """What ``/api/live/providers`` returns. Key material never appears here: only whether
        a key is present."""
        rows = []
        for provider in self.providers.values():
            enabled = _safely(provider.enabled, False)
            if enabled:
                state = "delayed" if provider.delayed else "live"
            else:
                state = "key_needed" if provider.needs_key else "off"
            rows.append({
                "name": provider.name, "label": provider.label, "enabled": enabled,
                "needs_key": provider.needs_key, "capabilities": sorted(provider.capabilities),
                "delayed": provider.delayed, "state": state,
                "budget": self.budget.usage(provider.name), "note": _safely(provider.note, None),
            })
        return rows

    def list_matches(self, start_utc: datetime, end_utc: datetime,
                     only: str | None = None) -> tuple[list[LiveMatch], list[dict]]:
        matches: list[LiveMatch] = []
        errors: list[dict] = []
        for provider in ([self.get(only)] if only else self.providers.values()):
            if "fixtures" not in provider.capabilities or not _safely(provider.enabled, False):
                continue
            try:
                matches += provider.list_matches(start_utc, end_utc)
            except (FetchError, ProviderError) as exc:
                errors.append({"provider": provider.name, "label": provider.label, "message": str(exc)})
            except Exception:  # noqa: BLE001 - a dead provider must not blank the page
                log.exception("%s: list_matches failed", provider.name)
                errors.append({"provider": provider.name, "label": provider.label,
                               "message": f"{provider.label} failed unexpectedly."})
        # Unconfirmed kick-offs go last.
        matches.sort(key=lambda m: (m.kickoff_utc is None, m.kickoff_utc or datetime.min, m.competition,
                                    m.home.name))
        return matches, errors

    def get_match(self, provider_name: str, match_id: str) -> LiveMatch:
        provider = self.get(provider_name)
        if not _safely(provider.enabled, False):
            raise ProviderError(f"{provider.label} is not enabled")
        return provider.get_match(match_id)


def _safely(call, default):
    try:
        return call()
    except Exception:  # noqa: BLE001
        log.exception("provider status check failed")
        return default


_registry: Registry | None = None


def registry() -> Registry:
    global _registry
    if _registry is None:
        _registry = Registry()
    return _registry


def reset(client: httpx.Client | None = None) -> Registry:
    """Replace the registry (tests inject an ``httpx.MockTransport`` client here)."""
    global _registry
    _registry = Registry(client)
    return _registry
