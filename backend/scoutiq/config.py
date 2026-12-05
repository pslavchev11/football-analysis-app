"""Filesystem locations. Read these as ``config.X`` (attribute access) so tests can repoint them."""

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = Path(os.environ.get("SCOUTIQ_DATA_DIR") or REPO_ROOT / "data").resolve()
RAW_DIR = DATA_DIR / "raw" / "statsbomb"
PARQUET_DIR = DATA_DIR / "parquet"
# The app's own state (HTTP cache, request budgets, replay sessions). SQLite, not DuckDB: request
# handlers write it, and the Parquet store must stay read-only outside the ingest.
APP_DB = DATA_DIR / "app.db"
# Provider keys may live here instead of the process environment. Never committed.
ENV_FILE = REPO_ROOT / ".env"
# Coaching notes the model may cite next to the findings. Checked in; coaches add their own here.
PLAYBOOK_DIR = REPO_ROOT / "backend" / "playbook"
# Downloaded model files (the embedder; llama-server's cache when LLAMA_CACHE points here). Gitignored.
MODELS_DIR = Path(os.environ.get("SCOUTIQ_MODELS_DIR") or REPO_ROOT / "models").resolve()
