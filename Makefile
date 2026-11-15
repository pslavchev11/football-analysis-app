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

.PHONY: setup ingest api test lint web-setup web web-build web-test design-check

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

# Frontend (needs Node 22+).
web-setup:
	cd frontend && npm install

web:
	cd frontend && npm run dev

web-build:
	cd frontend && npm run build

web-test:
	cd frontend && npm test && npm run lint

# Needs `make web` running in another terminal and Chrome or Edge installed: the URL scan is the
# real check, the source scan is regex only. Exit 0 is clean, 2 means findings, 1 means a target
# could not be scanned (which is a failure, not a pass). Runs from the repo root on purpose: the
# detector reads .impeccable/config.json and DESIGN.md from the working directory.
# App routes render real data, so the API must answer first: without it every page would show its
# error state and pass trivially. WEB can point at another dev server (make design-check WEB=...).
WEB ?= http://localhost:5173
DESIGN_ROUTES := kit c/55/282 c/55/282/team/772 c/55/282/team/772/chances match/3943043

design-check:
	curl -fsS http://127.0.0.1:8000/api/health > /dev/null || (echo "The API is not running: start it with make api" && exit 1)
	npx -y impeccable detect frontend/src/
	for route in $(DESIGN_ROUTES); do npx -y impeccable detect $(WEB)/$$route || exit $$?; done
