"""How often does the model's wording pass validation? Runs the grounded report for every team.

    python scripts/llm_eval.py [competition_id] [season_id] [--limit N] [--team NAME]    (default: Euro 2024)

``--team`` evaluates one team and writes ``data/llm_eval.<name>.json`` instead.

Needs ``make llm`` running. Writes ``data/llm_eval.json``: per section whether the first attempt
passed, the retry passed or the rule-based text was used, the seconds it took, and the ten most
common validator errors. The target is 80% of sections using the model's wording. If the result
is lower, fix the prompt for the commonest error (and bump ``PROMPT_VERSION``); never loosen the
number check to raise the score. Read the generated lines once yourself: the validator cannot
catch an invented qualitative claim.
"""

import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scoutiq import config, store  # noqa: E402
from scoutiq.analytics.scope import team_scope  # noqa: E402
from scoutiq.llm import client as llm_client  # noqa: E402
from scoutiq.llm import db, prompts, report  # noqa: E402


def outcome(section: dict) -> str:
    if section["source"] == "model":
        return "first_attempt" if section["attempts"] == 1 else "after_retry"
    return "fallback"


def main(argv: list[str]) -> int:
    limit = None
    if "--limit" in argv:
        at = argv.index("--limit")
        limit = int(argv[at + 1])
        argv = argv[:at] + argv[at + 2:]
    only = None
    if "--team" in argv:
        at = argv.index("--team")
        only = argv[at + 1].casefold()
        argv = argv[:at] + argv[at + 2:]
    cid, sid = (int(a) for a in (argv + ["55", "282"][len(argv):])[:2])
    client = llm_client.get_client()
    health = client.health()
    if not health["ok"]:
        print(f"The model is {health['state']}. Start it with: make llm")
        return 1
    store.refresh_views()
    teams = store.fetch_dicts(
        """
        SELECT team_id, any_value(name) AS name FROM (
            SELECT home_team_id AS team_id, home_team_name AS name FROM matches
            WHERE competition_id = $cid AND season_id = $sid
            UNION ALL
            SELECT away_team_id, away_team_name FROM matches
            WHERE competition_id = $cid AND season_id = $sid)
        GROUP BY team_id ORDER BY name""",
        {"cid": cid, "sid": sid})
    if only is not None:
        teams = [t for t in teams if t["name"].casefold() == only]
        if not teams:
            print(f"No team named {only!r} in ({cid}, {sid}).")
            return 1
    teams = teams[:limit]

    results, keys = [], []
    for n, team in enumerate(teams, start=1):
        inputs = report.load_inputs(team["team_id"], team_scope(team["team_id"], cid, sid))
        started = time.monotonic()
        sections, done = [], {}
        for name, payload in report.generate(inputs, client, refresh=True):
            if name == "done":
                done = payload
            elif payload["reason_code"] not in ("caveats", "empty_section"):  # those never reach the model
                sections.append({"section": payload["section"], "outcome": outcome(payload),
                                 "reason_code": payload["reason_code"], "attempts": payload["attempts"],
                                 "seconds": payload["seconds"], "lines": payload["lines"]})
        keys.append(done.get("cache_key"))
        results.append({"team_id": team["team_id"], "team": team["name"],
                        "seconds": round(time.monotonic() - started, 1), "sections": sections})
        print(f"[{n}/{len(teams)}] {team['name']}: "
              + ", ".join(f"{s['section']}={s['outcome']}" for s in sections)
              + f" ({results[-1]['seconds']} s)", flush=True)

    all_sections = [s for r in results for s in r["sections"]]
    counts = Counter(s["outcome"] for s in all_sections)
    total = len(all_sections) or 1
    errors, kinds = Counter(), Counter()
    marks = ",".join("?" * len(keys))
    for (text,) in db.connect().execute(
            f"SELECT errors FROM llm_log WHERE kind = 'report' AND cache_key IN ({marks})", keys):
        for line in filter(None, text.split("\n")):
            code = line.split(": ", 1)[-1]
            errors[code] += 1
            kinds[code.split(":")[0]] += 1
    summary = {
        "competition_id": cid, "season_id": sid, "model": health["model"],
        "prompt_version": prompts.PROMPT_VERSION, "teams": len(results), "sections": len(all_sections),
        "first_attempt": counts["first_attempt"], "after_retry": counts["after_retry"],
        "fallback": counts["fallback"],
        "model_wording_share": round((counts["first_attempt"] + counts["after_retry"]) / total, 3),
        "median_seconds_per_report": round(statistics.median(r["seconds"] for r in results), 1),
        "median_seconds_per_section": round(statistics.median(s["seconds"] for s in all_sections), 1)
        if all_sections else None,
        "error_kinds": dict(kinds.most_common()),
        "most_common_errors": [{"error": e, "count": c} for e, c in errors.most_common(10)],
    }
    # A one-team run must not overwrite the full evaluation.
    out = config.DATA_DIR / ("llm_eval.json" if only is None else f"llm_eval.{only.replace(' ', '_')}.json")
    out.write_text(json.dumps({"summary": summary, "teams": results}, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=1))
    print(f"written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
