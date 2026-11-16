"""Ask the analyst: one question, two model calls, a deterministic query between them.

Call one maps the question to one of eight fixed intents; its output is enum-constrained, so a
question cannot steer the backend anywhere else. The backend then builds FACTS: sentences written
by templates here, with the numbers formatted the way the metric catalogue says. Call two phrases
those facts and is checked by the same validator as the report. The model never sees match data
and never computes; if its phrasing fails twice, the fact sentences are the answer.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from .. import store
from ..analytics import charts
from ..analytics.profile import build_profile
from ..analytics.scope import Scope, team_scope
from ..findings.assemble import team_findings, team_players
from ..findings.rules import CATEGORIES, PLAYER_MIN_MINUTES, Finding
from . import client as llm_client
from . import db, prompts
from .client import LLMClient
from .report import ask_model, team_names, words_of
from .schemas import routing_schema, section_schema

INTENTS = ("overview", "findings_by_category", "metric_value", "compare_team", "key_players",
           "formations", "set_pieces", "unsupported")
UNSUPPORTED_REPLY = ("I can answer questions about this opponent's style, a specific metric, a "
                     "comparison with another team in this competition, key players, formations and "
                     "set pieces.")
MAX_QUESTION = 300
OVERVIEW_FINDINGS = 5
KEY_PLAYERS = 3
# compared when the question names another team but no metric
COMPARE_DEFAULT = ("npxg_p90", "npxga_p90", "shots_p90", "ppda", "field_tilt", "pass_share")
SET_PIECE_METRICS = ("sp_xg_p90", "sp_xga_p90")
SET_PIECE_FINDINGS = ("F13", "F14")


class ModelUnavailable(Exception):
    """Routing needs the model; without it there is no answer to give."""


@dataclass
class Context:
    profile: dict
    findings: list[Finding]
    players: list[dict]
    formations: dict
    other_teams: list[str]  # names in this competition-season, without the opponent itself
    other_profile: Callable[[str], dict | None]  # the named team's profile, same periods
    team_words: set[str] = field(default_factory=set)

    @property
    def team(self) -> str:
        return self.profile["team"]["name"]

    @property
    def metrics(self) -> dict[str, dict]:
        return {m["key"]: m for m in self.profile["metrics"]}


def load_context(team_id: int, scope: Scope) -> Context:
    """Raises ``LookupError`` when the team has no events in the sample."""
    cid, sid = scope.competition_id, scope.season_id
    profile = build_profile(team_id, scope)
    names = team_names(cid, sid)

    def other_profile(name: str) -> dict | None:
        rows = store.fetch_dicts(
            """
            SELECT team_id FROM (
                SELECT home_team_id AS team_id, home_team_name AS name FROM matches
                WHERE competition_id = $cid AND season_id = $sid
                UNION ALL
                SELECT away_team_id, away_team_name FROM matches
                WHERE competition_id = $cid AND season_id = $sid)
            WHERE name = $name LIMIT 1""",
            {"cid": cid, "sid": sid, "name": name})
        if not rows:
            return None
        other_id = rows[0]["team_id"]
        # the other team's whole competition-season, over the same periods as the sample
        return build_profile(other_id, team_scope(other_id, cid, sid, max_period=scope.max_period))

    return Context(profile, team_findings(profile, scope), team_players(scope), charts.formations(scope),
                   [n for n in names if n != profile["team"]["name"]], other_profile, words_of(names))


# --- facts ----------------------------------------------------------------------------------------


def _value(metric: dict, value: float | None) -> str:
    if value is None:
        return "not available"
    text = f"{value:.{metric['decimals']}f}"
    return f"{text}%" if metric["unit"] == "%" else f"{text} {metric['unit']}"


def _metric_fact(m: dict) -> str:
    if m["value"] is None:
        return f"{m['label']} cannot be computed for this sample."
    text = f"{m['label']}: {_value(m, m['value'])}."
    if m.get("mean") is not None:
        text += f" The competition average is {_value(m, m['mean'])}"
        if m.get("rank") is not None:
            text += f"; rank {m['rank']} of {m['of']}, where 1 is the highest value"
        text += "."
    return text


def _finding_fact(f: Finding) -> str:
    return f"{f.title}. {f.detail} {f.implication}"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}es" if word.endswith("ch") else f"{n} {word}s"


def _overview(ctx: Context, route: dict) -> list[str] | None:
    if not ctx.findings:
        return ["No finding stands out from the competition average in this sample."]
    return [_finding_fact(f) for f in ctx.findings[:OVERVIEW_FINDINGS]]


def _by_category(ctx: Context, route: dict) -> list[str] | None:
    category = route["category"]
    if not category:
        return None
    found = [_finding_fact(f) for f in ctx.findings if f.category == category]
    return found or [f"No finding in the {category.replace('_', ' ')} category for this sample."]


def _metric_value(ctx: Context, route: dict) -> list[str] | None:
    metric = ctx.metrics.get(route["metric_key"])
    return [_metric_fact(metric)] if metric else None


def _compare(ctx: Context, route: dict) -> list[str] | None:
    other_name = route["other_team"]
    other = ctx.other_profile(other_name) if other_name in ctx.other_teams else None
    if other is None:
        return None
    theirs = {m["key"]: m for m in other["metrics"]}
    keys = [route["metric_key"]] if route["metric_key"] in ctx.metrics else COMPARE_DEFAULT
    facts = [f"{ctx.metrics[k]['label']}: {ctx.team} {_value(ctx.metrics[k], ctx.metrics[k]['value'])}, "
             f"{other_name} {_value(theirs[k], theirs[k]['value'])}." for k in keys if k in theirs]
    facts.append(f"Samples: {ctx.team} {_plural(ctx.profile['sample']['matches'], 'match')}, "
                 f"{other_name} {_plural(other['sample']['matches'], 'match')}.")
    return facts


def _key_players(ctx: Context, route: dict) -> list[str] | None:
    def output(p: dict) -> float:
        return (p["per90"]["npxg"] or 0) + (p["per90"]["xa"] or 0)

    regulars = [p for p in ctx.players if p["mins"] >= PLAYER_MIN_MINUTES]
    if not regulars:
        return [f"No player has {PLAYER_MIN_MINUTES:.0f} minutes in this sample."]
    top = sorted(regulars, key=lambda p: (-output(p), p["display_name"]))[:KEY_PLAYERS]
    return [f"{p['display_name']}: {p['per90']['npxg'] or 0:.2f} npxG and {p['per90']['xa'] or 0:.2f} xA "
            f"per 90 in {p['mins']:.0f} minutes." for p in top]


def _formations(ctx: Context, route: dict) -> list[str] | None:
    starts = ctx.formations.get("formations") or []
    if not starts:
        return ["No starting formation is recorded for this sample."]
    total = sum(f["starts"] for f in starts)
    facts = [f"Started in a {f['formation']} in {f['starts']} of {_plural(total, 'match')}." for f in starts]
    shifts = len(ctx.formations.get("shifts") or [])
    facts.append(f"Changed formation during a match {_plural(shifts, 'time')}." if shifts
                 else "No formation change during a match is recorded.")
    return facts


def _set_pieces(ctx: Context, route: dict) -> list[str] | None:
    facts = [_metric_fact(ctx.metrics[k]) for k in SET_PIECE_METRICS if k in ctx.metrics]
    return facts + [_finding_fact(f) for f in ctx.findings if f.id in SET_PIECE_FINDINGS]


_BUILDERS: dict[str, Callable[[Context, dict], list[str] | None]] = {
    "overview": _overview, "findings_by_category": _by_category, "metric_value": _metric_value,
    "compare_team": _compare, "key_players": _key_players, "formations": _formations,
    "set_pieces": _set_pieces,
}


def build_facts(ctx: Context, route: dict) -> list[dict] | None:
    """``[{"id": "Q01", "text": ...}]`` for a routed question. ``None`` means unsupported, which
    includes an intent whose required parameter the routing left empty."""
    builder = _BUILDERS.get(route.get("intent", ""))
    texts = builder(ctx, route) if builder else None
    if not texts:
        return None
    return [{"id": f"Q{i:02d}", "text": text} for i, text in enumerate(texts, start=1)]


# --- the two calls --------------------------------------------------------------------------------


def _route(ctx: Context, question: str, client: LLMClient) -> dict:
    """Raises ``LLMError``. Anything outside the enums becomes empty, so the result is always safe
    to act on even if a server ignores the schema."""
    keys, categories = list(ctx.metrics), list(CATEGORIES)
    messages = [{"role": "system", "content": prompts.ROUTING_SYSTEM},
                {"role": "user", "content": prompts.routing_request(
                    ctx.team, ctx.profile["metrics"], categories, ctx.other_teams, question)}]
    started = time.monotonic()
    data = client.complete_json(messages, routing_schema(INTENTS, keys, categories, ctx.other_teams), 80)
    db.log_call("ask_route", None, None, 1, messages, str(data), [], time.monotonic() - started)

    def pick(name: str, allowed: list[str]) -> str:
        value = data.get(name)
        return value if isinstance(value, str) and value in allowed else ""

    return {"intent": pick("intent", list(INTENTS)) or "unsupported", "metric_key": pick("metric_key", keys),
            "category": pick("category", categories), "other_team": pick("other_team", ctx.other_teams)}


def _unsupported() -> dict:
    return {"intent": "unsupported", "lines": [{"text": UNSUPPORTED_REPLY, "fact_ids": []}], "facts": [],
            "source": "rule_based"}


def answer(ctx: Context, question: str, client: LLMClient | None = None) -> dict:
    """``{"intent", "lines": [{"text", "fact_ids"}], "facts": [{"id", "text"}], "source"}``.

    The facts are always returned, so the UI can show what the answer was built from.
    Raises ``ModelUnavailable``, ``LLMBusy``, or ``LLMError`` when the routing call fails.
    """
    client = client or llm_client.get_client()
    question = " ".join(question.split())[:MAX_QUESTION]
    health = client.health()
    if not health["ok"]:
        raise ModelUnavailable("The model is still loading." if health["state"] == "loading"
                               else "The model is not running.")
    with llm_client.slot():
        route = _route(ctx, question, client)
        facts = build_facts(ctx, route)
        if facts is None:
            return _unsupported()
        sample = ctx.profile["sample"]
        lines, _, _ = ask_model(
            client, "ask", None, route["intent"], prompts.ANSWER_SYSTEM,
            prompts.answer_request(ctx.team, sample, facts, question),
            section_schema([f["id"] for f in facts], (), max_lines=3, id_key="fact_ids"),
            {f["id"]: f["text"] for f in facts}, set(), sample["matches"], ctx.team_words,
            "fact_ids", "fact")
    if lines is None:  # the facts are already sentences; they are the answer
        return {"intent": route["intent"], "facts": facts, "source": "rule_based",
                "lines": [{"text": f["text"], "fact_ids": [f["id"]]} for f in facts]}
    return {"intent": route["intent"], "facts": facts, "source": "model",
            "lines": [{"text": line["text"], "fact_ids": line["fact_ids"]} for line in lines]}
