"""The optional model wording: status, the grounded report as a stream, ask, playbook, feedback.

Everything here degrades to the rule-based text. With no model running, the grounded report
still answers: four rule-based sections and the reason.
"""

import asyncio
import json
import threading
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ...analytics.scope import team_scope
from ...findings.report import SECTIONS
from ...llm import ask, db, playbook, report
from ...llm import client as llm_client
from ...llm.client import LLMBusy, LLMError
from ...llm.embedder import get_embedder
from .teams import Sample, sample

router = APIRouter()

KEEP_ALIVE = 10.0  # seconds between comments while a section is being written, or proxies drop it
POLL = 0.5  # how often a waiting stream checks whether the browser is still there
SECTION_KEYS = tuple(key for key, _ in SECTIONS)


@router.get("/llm/status")
def status() -> dict:
    """``local`` is false when ``SCOUTIQ_LLM_URL`` points off this machine: findings then leave it."""
    client = llm_client.get_client()
    health = client.health()
    try:
        notes = len(playbook.load())
    except playbook.PlaybookError:
        notes = 0
    return {"state": health["state"], "model": health["model"], "local": client.local,
            "playbook_notes": notes, "embedder": get_embedder().name}


def _sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


@router.get("/teams/{team_id}/report/grounded")
async def grounded_report(request: Request, s: Sample = Depends(sample), refresh: bool = False,
                          ) -> StreamingResponse:
    """Server-Sent Events: ``event: section`` four times, then ``event: done``.

    A model that is busy with another report is ``event: error`` with ``code: "busy"`` rather than
    an HTTP status, because an ``EventSource`` cannot read the body of a failed response.
    The model call blocks, so it runs in the thread pool while this coroutine keeps the stream
    alive and watches for the browser going away; the generation then stops between sections.
    """
    try:
        inputs = await run_in_threadpool(report.load_inputs, s.team_id, s.scope)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    except playbook.PlaybookError as exc:
        raise HTTPException(500, f"The playbook has a broken note: {exc}") from None

    stop = threading.Event()
    sections = report.generate(inputs, refresh=refresh, stopped=stop.is_set)

    async def events():
        pending = None
        try:
            while True:
                pending = asyncio.ensure_future(run_in_threadpool(next, sections, None))
                last_write = time.monotonic()
                while not pending.done():
                    await asyncio.wait({pending}, timeout=POLL)
                    if pending.done():
                        break
                    if await request.is_disconnected():
                        return
                    if time.monotonic() - last_write >= KEEP_ALIVE:
                        last_write = time.monotonic()
                        yield ": keep-alive\n\n"
                item, pending = pending.result(), None
                if item is None:
                    return
                yield _sse(*item)
        except LLMBusy as exc:
            yield _sse("error", {"code": "busy", "message": str(exc)})
        finally:
            # A call that is under way cannot be cancelled. Let it finish, then close the generator
            # so the slot is released and no further section is started.
            stop.set()
            if pending is not None and not pending.done():
                pending.add_done_callback(lambda _: sections.close())
            else:
                sections.close()

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=ask.MAX_QUESTION)
    competition_id: int
    season_id: int
    last_n: int | None = Field(None, ge=1)
    venue: Literal["home", "away"] | None = None
    max_period: int = Field(4, ge=1, le=4)


@router.post("/teams/{team_id}/ask")
def ask_analyst(team_id: int, body: AskRequest) -> dict:
    if not body.question.strip():
        raise HTTPException(422, "The question is empty.")
    try:
        scope = team_scope(team_id, body.competition_id, body.season_id, body.last_n, body.venue,
                           body.max_period)
        return ask.answer(ask.load_context(team_id, scope), body.question)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    except ask.ModelUnavailable as exc:
        raise HTTPException(503, str(exc)) from None
    except LLMBusy as exc:
        raise HTTPException(409, str(exc)) from None
    except LLMError as exc:
        raise HTTPException(502, str(exc)) from None


@router.get("/playbook/{note_id}")
def playbook_note(note_id: str) -> dict:
    try:
        note = playbook.get(note_id)
    except playbook.PlaybookError as exc:
        raise HTTPException(500, f"The playbook has a broken note: {exc}") from None
    if note is None:
        raise HTTPException(404, f"Playbook note '{note_id}' not found")
    return note.to_dict()


class Feedback(BaseModel):
    cache_key: str = Field(min_length=1, max_length=64)
    section: Literal[SECTION_KEYS]  # type: ignore[valid-type]
    line_index: int = Field(ge=0, le=20)
    rating: Literal[1, -1]
    comment: str | None = Field(None, max_length=500)


@router.post("/llm/feedback")
def feedback(body: Feedback) -> dict:
    """A thumb per line, kept with the prompt and output (``llm_log`` shares the ``cache_key``).
    A changed mind is a new row; the latest row for a line is the one that counts."""
    db.connect().execute(
        "INSERT INTO llm_feedback (created_at, cache_key, section, line_index, rating, comment) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (time.time(), body.cache_key, body.section, body.line_index, body.rating,
         (body.comment or "").strip() or None))
    return {"ok": True}
