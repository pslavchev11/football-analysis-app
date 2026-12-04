"""Measure the local model on one real section prompt, three times.

    python scripts/llm_bench.py [team_id] [competition_id] [season_id]     (default: Spain, Euro 2024)

Needs ``make llm`` running and the competition ingested. Prints prompt tokens, output tokens,
tokens per second and seconds per call. The first call pays for the whole prompt; the next two
show what the server's prompt cache saves. Put the numbers in the README with the machine.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scoutiq import store  # noqa: E402
from scoutiq.analytics.scope import team_scope  # noqa: E402
from scoutiq.llm import client as llm_client  # noqa: E402
from scoutiq.llm import prompts, report  # noqa: E402
from scoutiq.llm.schemas import section_schema  # noqa: E402

RUNS = 3


def main(argv: list[str]) -> int:
    team_id, cid, sid = (int(a) for a in (argv + ["772", "55", "282"][len(argv):])[:3])
    client = llm_client.get_client()
    health = client.health()
    if not health["ok"]:
        print(f"The model is {health['state']}. Start it with: make llm")
        return 1
    store.refresh_views()
    inputs = report.load_inputs(team_id, team_scope(team_id, cid, sid))
    section = next((s for s in inputs.baseline["sections"]
                    if any(line["finding_ids"] for line in s["lines"])), None)
    if section is None:
        print("This team has no findings; pick another one.")
        return 1
    allowed = [i for line in section["lines"] for i in line["finding_ids"]]
    prefix = prompts.report_prefix(inputs.profile["team"]["name"], inputs.profile["sample"],
                                   inputs.findings, inputs.notes)
    messages = [{"role": "system", "content": prompts.REPORT_SYSTEM},
                {"role": "user", "content": prompts.section_request(prefix, section["title"], allowed)}]
    schema = section_schema(allowed, {n.id for n in inputs.notes})

    print(f"model: {health['model']}   section: {section['title']}   findings: {len(inputs.findings)}   "
          f"notes: {len(inputs.notes)}")
    print(f"{'run':>3} {'prompt tok':>10} {'cached':>7} {'output tok':>10} {'prompt tok/s':>12} "
          f"{'output tok/s':>12} {'seconds':>8}")
    for run in range(1, RUNS + 1):
        started = time.monotonic()
        with llm_client.slot():
            client.complete_json(messages, schema)
        seconds = time.monotonic() - started
        usage, timings = client.last_stats["usage"], client.last_stats["timings"]

        def rate(key: str) -> str:
            value = timings.get(key)  # noqa: B023
            return f"{value:.1f}" if isinstance(value, int | float) else "n/a"

        print(f"{run:>3} {usage.get('prompt_tokens', 'n/a'):>10} {timings.get('cache_n', 'n/a'):>7} "
              f"{usage.get('completion_tokens', 'n/a'):>10} {rate('prompt_per_second'):>12} "
              f"{rate('predicted_per_second'):>12} {seconds:>8.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
