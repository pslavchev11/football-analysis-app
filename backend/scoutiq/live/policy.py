"""How long a cached provider response may be served, by what it contains.

Polling a finished match wastes a free quota; polling a live one too slowly is useless. The
slow providers have their own numbers: API-Football allows 100 requests a day, which one match
polled every minute would use up before full time.
"""

from datetime import datetime, timedelta

from .models import IN_PLAY, LiveMatch

IDLE = 600
DAY = 86400
SOON = timedelta(minutes=15)
# A feed can leave a finished match unfinished for hours; past this it is not about to change.
MAX_MATCH = timedelta(hours=3)

_LIST_LIVE = {"api_football": 900}
_MATCH_LIVE = {"football_data": 60, "api_football": 900}


def _active(match: LiveMatch, now: datetime) -> bool:
    """In play, or close enough to kick-off that the status is about to change."""
    if match.status in IN_PLAY:
        return True
    if match.status != "SCHEDULED" or match.kickoff_utc is None:
        return False
    return match.kickoff_utc - SOON <= now <= match.kickoff_utc + MAX_MATCH


def list_ttl(provider: str, matches: list[LiveMatch], end_utc: datetime, now: datetime) -> float:
    if any(_active(m, now) for m in matches):
        return _LIST_LIVE.get(provider, 60)
    if end_utc <= now and all(m.status == "FT" for m in matches):
        return DAY
    return IDLE


def match_ttl(provider: str, match: LiveMatch, now: datetime) -> float | None:
    """None means the response is final and is kept for good."""
    if _active(match, now):
        return _MATCH_LIVE.get(provider, 30)
    if match.status == "FT":
        # Scorers and minutes get corrected after the whistle: a result read on the day is
        # refetched a day later, and only that later reading is permanent.
        settled = match.kickoff_utc is not None and match.fetched_at - match.kickoff_utc > timedelta(days=1)
        return None if settled else DAY
    return IDLE
