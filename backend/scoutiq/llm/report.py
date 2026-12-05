"""The grounded report: the three analytical sections rewritten by the model, one call each.

Section by section rather than in one call: every call returns a complete JSON object, the UI
can show a section as soon as it is done, and a section that fails falls back alone. The rule-based
report (``findings/report.py``) is both the fallback and the baseline, and is never changed here.

The caveats section never reaches the model. Sample size and confidence stay rule-based.
"""

import hashlib
import json
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from .. import store
from ..analytics.profile import build_profile
from ..analytics.scope import Scope
from ..findings.assemble import team_findings
from ..findings.report import build_report
from ..findings.rules import Finding
from . import client as llm_client
from . import db, playbook, prompts
from .client import LLMClient, LLMError
from .grounding import STRIP, validate_line
from .schemas import section_schema

CAVEATS = "caveats"
MAX_ATTEMPTS = 2

# Why a section carries the rule-based wording. The text is shown to the user.
REASONS = {
    "down": "The model is not running.",
    "loading": "The model is still loading.",
    "no_findings": "There are no findings in this sample, so there is nothing to rephrase.",
    "empty_section": "No finding belongs to this section.",
    "rejected": "The model's wording did not pass the number and name checks.",
    "llm_error": "The model did not answer.",
    "caveats": "Sample size and confidence are always stated by rule.",
}


@dataclass
class Inputs:
    team_id: int
    profile: dict
    findings: list[Finding]
    baseline: dict  # the rule-based report
    notes: list[playbook.Note]
    team_words: set[str]

    @property
    def sample_matches(self) -> int:
        return self.profile["sample"]["matches"]


def team_names(cid: int, sid: int) -> list[str]:
    rows = store.fetch_dicts(
        """
        SELECT DISTINCT name FROM (
            SELECT home_team_name AS name FROM matches WHERE competition_id = $cid AND season_id = $sid
            UNION ALL
            SELECT away_team_name FROM matches WHERE competition_id = $cid AND season_id = $sid)
        ORDER BY name""",
        {"cid": cid, "sid": sid})
    return [r["name"] for r in rows if r["name"]]


def words_of(names: list[str]) -> set[str]:
    """Every word of every team name: capitalised, and never a player the model made up."""
    return {w.strip(STRIP) for name in names for w in name.split()} - {""}


def build_inputs(team_id: int, profile: dict, findings: list[Finding], team_words: set[str]) -> Inputs:
    return Inputs(team_id, profile, findings, build_report(profile, findings),
                  playbook.retrieve(findings), team_words)


def load_inputs(team_id: int, scope: Scope) -> Inputs:
    """Raises ``LookupError`` when the team has no events in the sample."""
    profile = build_profile(team_id, scope)
    return build_inputs(team_id, profile, team_findings(profile, scope),
                        words_of(team_names(scope.competition_id, scope.season_id)))


def cache_key(inputs: Inputs, model: str) -> str:
    """Changes with the data, the sample, the prompt, the playbook or the model. Keyed on the team
    alone, "Last 3" would show the full-season wording and an edited note would change nothing."""
    material = [model, prompts.PROMPT_VERSION, [f.to_dict() for f in inputs.findings],
                [[n.id, n.sha] for n in inputs.notes], inputs.profile["sample"]]
    return hashlib.sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()


def source_text(f: Finding) -> str:
    return f"{f.title} {f.detail} {f.implication}"


def clean_lines(data: dict, id_key: str) -> list[dict] | None:
    """The answer's lines in our shape, or ``None`` when it is not the shape that was asked for.
    The grammar normally guarantees the shape; another server may not enforce the schema."""
    lines = data.get("lines")
    if not isinstance(lines, list) or not lines:
        return None
    out = []
    for line in lines:
        if not isinstance(line, dict) or not isinstance(line.get("text"), str) or not line["text"].strip():
            return None
        ids, notes = line.get(id_key, []), line.get("note_ids", [])
        if not isinstance(ids, list) or not isinstance(notes, list):
            return None
        # "" is the placeholder the schema allows when there are no notes to cite
        out.append({"text": line["text"].strip(), id_key: list(dict.fromkeys(str(i) for i in ids)),
                    "note_ids": list(dict.fromkeys(str(n) for n in notes if n))})
    return out


def check_lines(lines: list[dict] | None, sources: dict[str, str], note_ids: set[str],
                sample_matches: int, team_words: set[str], id_key: str) -> list[tuple[int, str, list[str]]]:
    """``(line number, error code, IDs cited on that line)`` for everything that is not grounded."""
    if lines is None:
        return [(0, "shape", [])]
    return [(n, code, line[id_key]) for n, line in enumerate(lines, start=1)
            for code in validate_line(line, sources, note_ids, sample_matches, team_words, id_key)]


def ask_model(client: LLMClient, kind: str, key: str | None, section: str | None, system: str, user: str,
              schema: dict, sources: dict[str, str], note_ids: set[str], sample_matches: int,
              team_words: set[str], id_key: str, source_word: str,
              stopped: Callable[[], bool] = lambda: False) -> tuple[list[dict] | None, int, str | None]:
    """Up to two attempts at one grounded answer: ``(lines, attempts, failure)``.

    ``lines`` is ``None`` when both attempts were rejected (``failure == "rejected"``) or the
    server failed (``"llm_error"``). Every attempt is logged with its prompt and its errors.
    """
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    for attempt in range(1, MAX_ATTEMPTS + 1):
        started = time.monotonic()
        try:
            data = client.complete_json(messages, schema)
        except LLMError as exc:
            db.log_call(kind, key, section, attempt, messages, "", [f"llm_error: {exc}"],
                        time.monotonic() - started)
            return None, attempt, "llm_error"
        lines = clean_lines(data, id_key)
        problems = check_lines(lines, sources, note_ids, sample_matches, team_words, id_key)
        output = json.dumps(data, ensure_ascii=False)
        db.log_call(kind, key, section, attempt, messages, output,
                    [f"line {n}: {code}" for n, code, _ in problems], time.monotonic() - started)
        if not problems:
            return lines, attempt, None
        if attempt == MAX_ATTEMPTS or stopped():
            break
        messages = messages + [{"role": "assistant", "content": output},
                               {"role": "user", "content": prompts.rejection(problems, source_word)}]
    return None, attempt, "rejected"


def _rule_based(section: dict, code: str, attempts: int = 0, seconds: float = 0.0) -> dict:
    return {"section": section["key"], "title": section["title"],
            "lines": [{**line, "note_ids": []} for line in section["lines"]],
            "source": "rule_based", "reason_code": code, "reason": REASONS[code],
            "attempts": attempts, "seconds": round(seconds, 2)}


def _done(key: str, model: str | None, seconds: float, cached: bool, notes: list[dict]) -> dict:
    return {"cache_key": key, "model": model, "seconds": round(seconds, 2), "cached": cached,
            "notes": notes}


def stored(key: str) -> dict | None:
    row = db.connect().execute("SELECT payload FROM llm_report WHERE cache_key = ?", (key,)).fetchone()
    return json.loads(row[0]) if row else None


def generate(inputs: Inputs, client: LLMClient | None = None, refresh: bool = False,
             stopped: Callable[[], bool] = lambda: False) -> Iterator[tuple[str, dict]]:
    """Yields ``("section", {...})`` four times, then ``("done", {...})``.

    Raises ``LLMBusy`` (before the first event) when another job holds the model. ``stopped`` is
    asked between sections: a generation cannot be cancelled mid-call, but a closed tab must not
    cost two more calls. A report that was cut off is not stored.
    """
    client = client or llm_client.get_client()
    started = time.monotonic()
    sections = inputs.baseline["sections"]
    notes = [{"id": n.id, "title": n.title} for n in inputs.notes]
    health = client.health()
    model = health["model"] or client.model
    key = cache_key(inputs, model)

    def all_rule_based(code: str) -> Iterator[tuple[str, dict]]:
        for section in sections:
            yield "section", _rule_based(section, CAVEATS if section["key"] == CAVEATS else code)
        yield "done", _done(key, None, time.monotonic() - started, False, [])

    if not health["ok"]:
        yield from all_rule_based("loading" if health["state"] == "loading" else "down")
        return
    if not inputs.findings:  # never call the model with nothing to say
        yield from all_rule_based("no_findings")
        return
    payload = None if refresh else stored(key)
    if payload is not None:
        for section in payload["sections"]:
            yield "section", section
        yield "done", _done(key, payload["model"], payload["seconds"], True, payload["notes"])
        return

    by_id = {f.id: f for f in inputs.findings}
    note_ids = {n.id for n in inputs.notes}
    prefix = prompts.report_prefix(inputs.profile["team"]["name"], inputs.profile["sample"],
                                   inputs.findings, inputs.notes)
    out, complete = [], True
    with llm_client.slot():
        for section in sections:
            if stopped():
                return
            if section["key"] == CAVEATS:
                event = _rule_based(section, CAVEATS)
            else:
                allowed = [i for line in section["lines"] for i in line["finding_ids"]]
                event = _write_section(client, key, section, allowed, by_id, note_ids, prefix, inputs,
                                       stopped)
                complete = complete and event.get("reason_code") != "llm_error"
            out.append(event)
            yield "section", event
    seconds = time.monotonic() - started
    if complete and not stopped():  # a section lost to a server error should be tried again next time
        db.connect().execute(
            "INSERT OR REPLACE INTO llm_report VALUES (?, ?, ?, ?, ?, ?)",
            (key, inputs.team_id, time.time(), model, prompts.PROMPT_VERSION,
             json.dumps({"sections": out, "model": model, "seconds": round(seconds, 2), "notes": notes})))
    yield "done", _done(key, model, seconds, False, notes)


def _write_section(client: LLMClient, key: str, section: dict, allowed: list[str],
                   by_id: dict[str, Finding], note_ids: set[str], prefix: str, inputs: Inputs,
                   stopped: Callable[[], bool]) -> dict:
    if not allowed:  # an empty enum cannot be satisfied; the model would write filler
        return _rule_based(section, "empty_section")
    started = time.monotonic()
    lines, attempts, failure = ask_model(
        client, "report", key, section["key"], prompts.REPORT_SYSTEM,
        prompts.section_request(prefix, section["title"], allowed),
        section_schema(allowed, note_ids), {i: source_text(by_id[i]) for i in allowed}, note_ids,
        inputs.sample_matches, inputs.team_words, "finding_ids", "finding", stopped)
    seconds = time.monotonic() - started
    if lines is None:
        return _rule_based(section, failure, attempts, seconds)
    return {"section": section["key"], "title": section["title"], "lines": lines, "source": "model",
            "reason_code": None, "reason": None, "attempts": attempts, "seconds": round(seconds, 2)}

