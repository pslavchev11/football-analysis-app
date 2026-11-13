import pytest

from .conftest import MINI_MATCH_ID

# --- no data at all -------------------------------------------------------------------------


def test_health_without_data(data_dir, client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "data_ready": False, "competition_seasons": 0}


def test_catalogue_is_empty_without_data(data_dir, client):
    for path in ("/api/competitions", "/api/competitions/55/282/teams", "/api/competitions/55/282/matches"):
        r = client.get(path)
        assert (r.status_code, r.json()) == (200, []), path
    assert client.get("/api/matches/1").status_code == 404
    assert client.get("/api/matches/1/events").status_code == 404


# --- synthetic data (offline) ---------------------------------------------------------------


def test_refresh_picks_up_new_ingest(data_dir, client, mini_raw):
    from scoutiq.ingest.build import build_competition_season

    assert client.get("/api/health").json()["data_ready"] is False
    build_competition_season(999, 1)
    r = client.post("/api/admin/refresh")
    assert r.status_code == 200 and r.json()["competition_seasons"] == 1
    assert len(client.get("/api/competitions").json()) == 1


def test_mini_catalogue(mini_ingested, client):
    teams = client.get("/api/competitions/999/1/teams").json()
    assert teams == [
        {"team_id": 9001, "name": "Northfield", "n_matches": 1},
        {"team_id": 9002, "name": "Riverside", "n_matches": 1},
    ]
    (m,) = client.get("/api/competitions/999/1/matches").json()
    assert m == {
        "match_id": MINI_MATCH_ID, "date": "2030-06-01", "kick_off": "20:00:00.000", "stage": "Final",
        "match_week": None,
        "home": {"id": 9001, "name": "Northfield", "score": 1},
        "away": {"id": 9002, "name": "Riverside", "score": 0},
        "decided_by": "penalties", "shootout": {"home": 1, "away": 0}, "has_360": False,
    }
    assert client.get("/api/competitions/999/1/matches?team_id=9002").json() == [m]
    assert client.get("/api/competitions/999/1/matches?team_id=1").json() == []


def test_mini_unknown_ids_are_404(mini_ingested, client):
    for path in ("/api/competitions/1/1/teams", "/api/competitions/1/1/matches", "/api/matches/1",
                 "/api/matches/1/events"):
        r = client.get(path)
        assert r.status_code == 404 and "detail" in r.json(), path


def test_mini_match_detail(mini_ingested, client):
    m = client.get(f"/api/matches/{MINI_MATCH_ID}").json()
    assert m["stadium"] is None and m["referee"] is None
    home, away = m["lineups"]["home"], m["lineups"]["away"]
    # unused squad member is excluded; starters first, the substitute last
    assert [p["player_id"] for p in home] == [101, 107, 108, 109, 114]
    assert [p["started"] for p in home] == [True, True, True, True, False]
    assert home[3] == {"player_id": 109, "name": "Nuno Example de Nine Forward", "display_name": "Nine",
                       "jersey_number": 9, "started": True, "position": "Center Forward"}
    assert [p["player_id"] for p in away] == [201, 204, 206, 209]


def test_mini_events_filters(mini_ingested, client):
    base = f"/api/matches/{MINI_MATCH_ID}/events"
    events = client.get(base).json()
    assert [e["idx"] for e in events] == list(range(1, 17))
    assert len(events[0]) == 41
    assert events[9]["extra"] == {"advantage": True}  # served as an object
    assert [e["idx"] for e in client.get(f"{base}?types=Shot").json()] == [9, 15, 16]
    assert [e["idx"] for e in client.get(f"{base}?types=Shot,Carry&period=1").json()] == [5, 9]
    assert [e["idx"] for e in client.get(f"{base}?types=Shot&team_id=9002").json()] == [16]
    assert [e["idx"] for e in client.get(f"{base}?limit=3").json()] == [1, 2, 3]
    assert client.get(f"{base}?limit=10001").status_code == 422
    assert client.get(f"{base}?limit=0").status_code == 422


# --- real Euro 2024 data --------------------------------------------------------------------


@pytest.mark.data
def test_euro_health_and_competitions(euro, client):
    health = client.get("/api/health").json()
    assert health["data_ready"] is True and health["competition_seasons"] >= 1
    comps = client.get("/api/competitions").json()
    (c,) = [c for c in comps if (c["competition_id"], c["season_id"]) == euro]
    assert c["n_matches"] == 51 and c["n_teams"] == 24
    assert c["coverage"] == "full" and c["focus_team_id"] is None and c["international"] is True


@pytest.mark.data
def test_euro_teams(euro, client):
    teams = client.get("/api/competitions/55/282/teams").json()
    assert len(teams) == 24
    assert [t["name"] for t in teams] == sorted(t["name"] for t in teams)
    spain = next(t for t in teams if t["team_id"] == 772)
    assert spain["name"] == "Spain" and spain["n_matches"] == 7


@pytest.mark.data
def test_euro_matches(euro, client):
    matches = client.get("/api/competitions/55/282/matches").json()
    assert len(matches) == 51
    assert [m["date"] for m in matches] == sorted((m["date"] for m in matches), reverse=True)
    assert matches[0]["stage"] == "Final"
    assert len(client.get("/api/competitions/55/282/matches?team_id=772").json()) == 7


@pytest.mark.data
def test_euro_shootout_match(euro, client):
    m = client.get("/api/matches/3941020").json()  # Portugal v Slovenia
    assert m["decided_by"] == "penalties"
    assert m["shootout"] == {"home": 3, "away": 0}
    assert (m["home"]["name"], m["away"]["name"]) == ("Portugal", "Slovenia")
    for side in ("home", "away"):
        players = m["lineups"][side]
        assert sum(p["started"] for p in players) == 11
        assert [p["started"] for p in players] == sorted((p["started"] for p in players), reverse=True)
    kicks = client.get("/api/matches/3941020/events?types=Shot&period=5").json()
    assert len(kicks) == 6
    assert [e["idx"] for e in kicks] == sorted(e["idx"] for e in kicks)
