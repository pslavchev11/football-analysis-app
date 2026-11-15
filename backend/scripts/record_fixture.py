"""Record real provider responses into ``tests/fixtures/live/`` so mappers are written and tested
against what a provider actually sends, not against memory.

    python scripts/record_fixture.py openligadb
    python scripts/record_fixture.py espn
    python scripts/record_fixture.py football_data            (needs FOOTBALL_DATA_TOKEN)
    python scripts/record_fixture.py api_football <fixture>   (needs API_FOOTBALL_KEY; 2 requests)

Only the response body is written: never a header, and never a URL, so a key cannot end up in
the repository. The script refuses to save a body that contains the key itself.
"""

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scoutiq.live import settings  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "live"


def save(client: httpx.Client, name: str, url: str, headers: dict | None = None, secret: str = "") -> None:
    response = client.get(url, headers=headers or {})
    response.raise_for_status()
    body = response.json()
    text = json.dumps(body, ensure_ascii=False, indent=1)
    if secret and secret in text:
        raise SystemExit(f"{name}: the response echoes the key; not saved")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(f"saved {name} ({len(text)} characters)")


def openligadb(client: httpx.Client, args: list[str]) -> None:
    base = "https://api.openligadb.de/getmatchdata"
    save(client, "openligadb_current.json", f"{base}/bl1")  # the current matchday
    save(client, "openligadb_matchday.json", f"{base}/bl1/2026/1")  # a finished matchday
    save(client, "openligadb_match.json", f"{base}/83156")  # one finished match, with an own goal
    save(client, "openligadb_shootout.json", f"{base}/77186")  # cup tie, 3-3, 6-5 on penalties


def espn(client: httpx.Client, args: list[str]) -> None:
    base = "https://site.api.espn.com/apis/site/v2/sports/soccer"
    save(client, "espn_scoreboard.json", f"{base}/eng.1/scoreboard?dates=20261107")
    save(client, "espn_shootout.json", f"{base}/uefa.champions/scoreboard?dates=20260530")


def football_data(client: httpx.Client, args: list[str]) -> None:
    token = settings.get("FOOTBALL_DATA_TOKEN")
    if not token:
        raise SystemExit("Set FOOTBALL_DATA_TOKEN first")
    today = datetime.now(UTC).date()
    url = (f"https://api.football-data.org/v4/matches?dateFrom={today - timedelta(days=7)}"
           f"&dateTo={today + timedelta(days=3)}")
    save(client, "football_data_matches.json", url, {"X-Auth-Token": token}, token)


def api_football(client: httpx.Client, args: list[str]) -> None:
    key = settings.get("API_FOOTBALL_KEY")
    if not key or not args:
        raise SystemExit("Set API_FOOTBALL_KEY and pass a fixture ID")
    base, headers = "https://v3.football.api-sports.io", {"x-apisports-key": key}
    save(client, "api_football_fixture.json", f"{base}/fixtures?id={int(args[0])}", headers, key)


PROVIDERS = {"openligadb": openligadb, "espn": espn, "football_data": football_data,
             "api_football": api_football}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in PROVIDERS:
        raise SystemExit(__doc__)
    with httpx.Client(timeout=30, follow_redirects=True) as http:
        PROVIDERS[sys.argv[1]](http, sys.argv[2:])
