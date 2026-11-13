# ScoutIQ tasks. Uses uv when it is installed, otherwise a plain venv in backend/.venv.
# No make on your machine? The README lists the equivalent commands.

SET ?= euro2024

ifeq ($(OS),Windows_NT)
VENV_PY := ".venv/Scripts/python"
BOOT_PY := py -3.12
else
VENV_PY := ".venv/bin/python"
BOOT_PY := python3.12
endif

# "uv 0.13.x" when uv is on PATH; a shell error message (first word is not "uv") otherwise.
ifeq ($(firstword $(shell uv --version 2>&1)),uv)
PY := uv run python
SETUP := uv sync
else
PY := $(VENV_PY)
SETUP := $(BOOT_PY) -m venv .venv && $(VENV_PY) -m pip install --upgrade pip && $(VENV_PY) -m pip install -e . --group dev
endif

.PHONY: setup ingest api test lint

setup:
	cd backend && $(SETUP)

ingest:
	cd backend && $(PY) -m scoutiq.ingest --set $(SET)

api:
	cd backend && $(PY) -m uvicorn scoutiq.api.main:app --reload --port 8000

test:
	cd backend && $(PY) -m pytest

lint:
	cd backend && $(PY) -m ruff check .
