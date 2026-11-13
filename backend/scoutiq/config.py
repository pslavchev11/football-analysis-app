"""Filesystem locations. Read these as ``config.X`` (attribute access) so tests can repoint them."""

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = Path(os.environ.get("SCOUTIQ_DATA_DIR") or REPO_ROOT / "data").resolve()
RAW_DIR = DATA_DIR / "raw" / "statsbomb"
PARQUET_DIR = DATA_DIR / "parquet"
