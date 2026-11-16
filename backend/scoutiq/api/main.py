"""FastAPI app. Run with ``uvicorn scoutiq.api.main:app``."""

from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from .. import analytics, store
from .routers import catalog, live, llm, matches, teams


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.refresh_views()
    yield


app = FastAPI(title="ScoutIQ", version="0.1.0", lifespan=lifespan)

core = APIRouter()


def _health() -> dict:
    n = store.fetch_dicts("SELECT count(*) AS n FROM competitions")[0]["n"]
    return {"status": "ok", "data_ready": n > 0, "competition_seasons": n}


@core.get("/health")
def health() -> dict:
    return _health()


@core.post("/admin/refresh")
def refresh() -> dict:
    """Pick up a new ingest without restarting the server."""
    store.refresh_views()
    analytics.clear_caches()  # baselines and player ratings were computed from the old Parquet
    return _health()


for router in (core, catalog.router, matches.router, teams.router, live.router, llm.router):
    app.include_router(router, prefix="/api")
