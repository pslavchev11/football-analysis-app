"""Resumable downloader for individual StatsBomb open-data files.

Never clone the open-data repository (several GB with history); fetch single files.
"""

import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from .. import config

BASE_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data/"
TIMEOUT_SECONDS = 60.0
BACKOFF_SECONDS = (1, 2, 4, 8)  # one retry per entry, so up to 5 attempts in total

_sleep = time.sleep  # indirection so tests can skip the waiting


@dataclass
class DownloadReport:
    downloaded: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)  # 404 at the source
    failed: list[str] = field(default_factory=list)  # gave up after all retries

    def __str__(self) -> str:
        return (f"{len(self.downloaded)} downloaded, {len(self.skipped)} skipped, "
                f"{len(self.missing)} missing, {len(self.failed)} failed")


def raw_path(rel: str) -> Path:
    return config.RAW_DIR / rel


def _on_disk(rel: str) -> bool:
    target = raw_path(rel)
    return target.exists() and target.stat().st_size > 0


def _fetch_one(client: httpx.Client, rel: str) -> str:
    target = raw_path(rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    for attempt in range(len(BACKOFF_SECONDS) + 1):
        try:
            resp = client.get(BASE_URL + rel)
            if resp.status_code == 404:
                return "missing"
            if resp.status_code == 429 or resp.status_code >= 500:
                raise httpx.HTTPStatusError(f"HTTP {resp.status_code}", request=resp.request, response=resp)
            resp.raise_for_status()
            part.write_bytes(resp.content)
            os.replace(part, target)
            return "downloaded"
        except Exception:
            if attempt == len(BACKOFF_SECONDS):
                break
            _sleep(BACKOFF_SECONDS[attempt])
    part.unlink(missing_ok=True)
    return "failed"


def download(
    paths: list[str], workers: int = 8, refresh: bool = False, client: httpx.Client | None = None
) -> DownloadReport:
    """Fetch each relative path under the open-data ``data/`` directory into ``config.RAW_DIR``.

    Files already on disk are skipped unless ``refresh`` is set. A 404 is reported as
    ``missing`` and never aborts the run.
    """
    report = DownloadReport()
    todo = []
    for rel in paths:
        if not refresh and _on_disk(rel):
            report.skipped.append(rel)
        else:
            todo.append(rel)
    if not todo:
        return report  # nothing to fetch: do not pay for building an HTTP client
    owns_client = client is None
    if client is None:
        client = httpx.Client(timeout=TIMEOUT_SECONDS, follow_redirects=True)
    try:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            results = pool.map(lambda rel: _fetch_one(client, rel), todo)
            for rel, status in zip(todo, results, strict=True):
                getattr(report, status).append(rel)
    finally:
        if owns_client:
            client.close()
    return report
