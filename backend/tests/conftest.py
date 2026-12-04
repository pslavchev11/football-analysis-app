"""Shared fixtures.

Offline tests run against synthetic fixtures in a temp data dir. Tests marked ``data`` need
Euro 2024 ingested into the real data dir (``make ingest SET=euro2024``) and are skipped otherwise.
"""

import shutil
from pathlib import Path

import pytest

from scoutiq import analytics, config, store

FIXTURES = Path(__file__).parent / "fixtures"
MINI = (999, 1)  # synthetic competition-season
MINI_MATCH_ID = 900001

_REAL_PARQUET_DIR = config.PARQUET_DIR
_EURO_EVENTS = _REAL_PARQUET_DIR / "events" / "competition_id=55" / "season_id=282" / "part-0.parquet"


def _model_is_up() -> bool:
    import httpx

    from scoutiq.llm.client import DEFAULT_URL

    try:
        return httpx.get(f"{DEFAULT_URL}/health", timeout=3.0).status_code == 200
    except httpx.HTTPError:
        return False


def pytest_collection_modifyitems(items):
    skips = []
    if not _EURO_EVENTS.exists():
        skips.append(("data", "Euro 2024 is not ingested (make ingest SET=euro2024)"))
    if any("llm" in item.keywords for item in items) and not _model_is_up():
        skips.append(("llm", "no model server on 127.0.0.1:8081 (make llm)"))
    for keyword, reason in skips:
        for item in items:
            if keyword in item.keywords:
                item.add_marker(pytest.mark.skip(reason=reason))


@pytest.fixture(autouse=True)
def _fresh_analytics_caches():
    """Baselines and player ratings are cached per competition-season; tests swap the data dir."""
    analytics.clear_caches()
    yield
    analytics.clear_caches()


@pytest.fixture(autouse=True)
def _isolated_app_state(tmp_path_factory, monkeypatch):
    """The live layer's SQLite file and the ``.env`` fallback never touch the developer's own:
    a test must not spend a real request budget, read a real key or leave replay sessions behind."""
    from scoutiq.live import db

    state = tmp_path_factory.mktemp("app-state")
    monkeypatch.setattr(config, "APP_DB", state / "app.db")
    monkeypatch.setattr(config, "ENV_FILE", state / ".env")
    for name in ("FOOTBALL_DATA_TOKEN", "API_FOOTBALL_KEY", "SCOUTIQ_ENABLE_ESPN", "SCOUTIQ_LLM_URL",
                 "SCOUTIQ_LLM_MODEL", "SCOUTIQ_LLM_API_KEY", "SCOUTIQ_LLM_TIMEOUT"):
        monkeypatch.delenv(name, raising=False)
    yield
    db.close()


@pytest.fixture(autouse=True)
def _no_real_model():
    """No test reaches a model server by accident: the default client is a fake that is down.
    A test that wants answers installs its own ``FakeClient`` with ``llm_client.use``."""
    from scoutiq.llm import client as llm_client
    from scoutiq.llm import embedder

    llm_client.use(llm_client.FakeClient(state="down"))
    embedder.use(embedder.HashEmbedder())  # the real one downloads a model on first use
    yield
    llm_client.use(None)
    embedder.use(None)


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """An empty, isolated data dir; the store is re-pointed at it and restored afterwards."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw" / "statsbomb")
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "parquet")
    store.refresh_views()
    yield tmp_path
    monkeypatch.undo()
    store.refresh_views()


@pytest.fixture
def mini_raw(data_dir):
    """Raw synthetic files laid out like StatsBomb's, so the build runs with no network."""
    raw = config.RAW_DIR
    for src, rel in [
        ("mini_competitions.json", "competitions.json"),
        ("mini_matches.json", f"matches/{MINI[0]}/{MINI[1]}.json"),
        ("mini_match.json", f"events/{MINI_MATCH_ID}.json"),
        ("mini_lineups.json", f"lineups/{MINI_MATCH_ID}.json"),
    ]:
        target = raw / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / src, target)
    return raw


@pytest.fixture
def mini_ingested(mini_raw):
    from scoutiq.ingest.build import build_competition_season

    summary = build_competition_season(*MINI)
    store.refresh_views()
    return summary


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from scoutiq.api.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def euro():
    """Real data: make sure the store points at the real Parquet dir."""
    store.refresh_views()
    return (55, 282)
