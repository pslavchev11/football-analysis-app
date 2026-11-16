"""Match day: providers, fixtures, one match, its stream, and the replay."""

import asyncio
import time
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ...live import policy, service
from ...live.cache import FetchError
from ...live.insight import halftime_insight
from ...live.models import LiveMatch
from ...live.providers.base import MatchNotFound, ProviderError
from ...live.providers.replay import MAX_SPEED, match_clock

router = APIRouter(prefix="/live")

KEEP_ALIVE = 15.0  # seconds between comments on an idle stream, or proxies drop it
REPLAY_POLL = 2.0
MAX_RANGE = timedelta(days=3)


def _get_match(provider: str, match_id: str) -> LiveMatch:
    try:
        return service.registry().get_match(provider, match_id)
    except MatchNotFound as exc:
        raise HTTPException(404, str(exc)) from None
    except (FetchError, ProviderError) as exc:
        raise HTTPException(502, str(exc)) from None


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


@router.get("/providers")
def providers() -> list[dict]:
    return service.registry().describe()


@router.get("/matches")
def list_matches(
    start: datetime = Query(description="start of the range, ISO 8601, UTC"),
    end: datetime = Query(description="end of the range (exclusive), ISO 8601, UTC"),
    provider: str | None = None,
) -> dict:
    """Fixtures of every enabled provider in ``[start, end)``. The browser sends its local day as
    a UTC range, because "today" spans two UTC dates almost everywhere."""
    start, end = _utc(start), _utc(end)
    if not start < end <= start + MAX_RANGE:
        raise HTTPException(422, "end must be after start and at most 3 days later")
    try:
        matches, errors = service.registry().list_matches(start, end, provider)
    except MatchNotFound as exc:
        raise HTTPException(404, str(exc)) from None
    return {"matches": matches, "errors": errors}


@router.get("/matches/{provider}/{match_id}")
def get_match(provider: str, match_id: str) -> LiveMatch:
    return _get_match(provider, match_id)


def _poll_interval(provider: str, snapshot: LiveMatch) -> float:
    if provider == "replay":
        return REPLAY_POLL
    return policy.match_ttl(provider, snapshot, datetime.now(UTC)) or policy.DAY


@router.get("/stream/{provider}/{match_id}")
async def stream(provider: str, match_id: str, request: Request) -> StreamingResponse:
    """Server-Sent Events: ``event: snapshot`` with the whole ``LiveMatch`` whenever it changes.

    Whole snapshots, not deltas, so a reconnect needs no catching up. The stream ends after a
    full-time snapshot, and stops polling the provider as soon as the browser goes away: a
    closed tab must not keep spending a request budget.
    """
    first = await run_in_threadpool(_get_match, provider, match_id)  # 404/502 before the stream opens
    polls = "live_scores" in service.registry().get(provider).capabilities

    async def events():
        snapshot, sent = first, None
        last_write = time.monotonic()  # across polls: a 20 s half-time hold sends nothing new
        while True:
            # `fetched_at` moves on every poll; that alone is not news.
            body = snapshot.model_dump_json()
            fingerprint = snapshot.model_dump_json(exclude={"fetched_at"})
            if fingerprint != sent:
                sent = fingerprint
                last_write = time.monotonic()
                yield f"event: snapshot\ndata: {body}\n\n"
            if snapshot.status == "FT" or not polls:
                return
            wait_until = time.monotonic() + _poll_interval(provider, snapshot)
            while time.monotonic() < wait_until:
                if await request.is_disconnected():
                    return
                if time.monotonic() - last_write >= KEEP_ALIVE:
                    last_write = time.monotonic()
                    yield ": keep-alive\n\n"
                await asyncio.sleep(min(0.5, max(wait_until - time.monotonic(), 0)))
            try:
                snapshot = await run_in_threadpool(service.registry().get_match, provider, match_id)
            except (MatchNotFound, FetchError, ProviderError):
                continue  # keep the stream open on the last snapshot; the next poll may work

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class ReplayRequest(BaseModel):
    match_id: int
    speed: float = Field(1, ge=1, le=MAX_SPEED)
    start_minute: float = Field(0, ge=0, le=120)


@router.post("/replay")
def start_replay(body: ReplayRequest) -> dict:
    try:
        session = service.registry().replay.start(body.match_id, body.speed, body.start_minute)
    except MatchNotFound as exc:
        raise HTTPException(404, str(exc)) from None
    return {"session_id": session.session_id}


@router.get("/replay/{session_id}/summary")
def replay_summary(session_id: str) -> dict:
    """The match summary as it stands in the replay right now; the xG timeline grows with it."""
    try:
        return service.registry().replay.summary(session_id)
    except MatchNotFound as exc:
        raise HTTPException(404, str(exc)) from None


@router.get("/replay/{session_id}/insight")
def replay_insight(session_id: str, team_id: int) -> dict:
    """Halftime insight for one team; ``available`` is false until the first half is over."""
    replay = service.registry().replay
    try:
        session = replay.session(session_id)
        t, _ = replay.position(session)
        if t < match_clock(session.match_id).t1:
            return {"available": False, "insights": [], "reason": "The first half is still being played."}
        result = halftime_insight(session.match_id, team_id)
    except (MatchNotFound, LookupError) as exc:
        raise HTTPException(404, str(exc)) from None
    return {"available": True, "insights": result["insights"], "reason": result["reason"]}
