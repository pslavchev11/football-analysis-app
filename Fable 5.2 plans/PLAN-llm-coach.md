# PLAN-llm-coach

**Rank: 6 of 6.** It turns the findings into a written game plan and a question box. It comes last because it only phrases what the findings engine already knows, and the app must stay fully usable without it.
**Depends on:** PLAN-data-foundation, PLAN-analytics-findings, PLAN-opponent-hub (the Report tab). Independent of PLAN-live-match-centre.
**Size:** about 3 to 4 working days.

**What was and was not verified (2026-11-16).** The planning sandbox could not download model weights or run `llama-server` (Hugging Face and GitHub release downloads were blocked). So:

- **Verified by running:** the grounding validator and the schema builder in section 5 (every validator case in 8.1), and `sqlite-vec` 0.1.9 with the exact queries in 4.4.
- **Verified by reading current sources:** the `llama-server` flags and request shapes (its README on the `master` branch), the JSON-schema grammar limits (its grammars README), the model's licence, file name and size (the GGUF repository page), and the `fastembed` 0.9.1 API (installed package).
- **Not verified:** generation speed, output quality, and how often the model passes validation. Step 9 makes the executor measure all three and record them. Treat every threshold about model behaviour as a target, not a measurement.

---

## 0. Shared ground truth (identical in all six plans)

**Product.** ScoutIQ is a local-first opponent-analysis workstation for football coaches and analysts. Three jobs: (1) profile an opponent from event data, (2) show the evidence behind every claim, (3) follow a match day. It runs entirely on localhost.

**Repo layout:** `backend/scoutiq/{ingest,analytics,findings,live,llm,api}/`, `backend/playbook/`, `frontend/src/`, `data/` (gitignored: `raw/`, `parquet/`, `app.db`), `models/` (gitignored).

**Stack (verified 2026-11-13/16):** Python 3.12, FastAPI 0.162, DuckDB 2.0, httpx 0.28, SQLite (standard library), `sqlite-vec` 0.1.9, `fastembed` 0.9.1. Frontend Vite 8.3, React 19.3, TypeScript 7.0, Tailwind 4.3, @tanstack/react-query 5.107. Read current docs for these versions; do not downgrade.

**Conventions.** API prefix `/api` on `127.0.0.1:8000`; frontend on `5173`; **`llama-server` on `127.0.0.1:8081`**. Dev dataset Euro 2024 = `(55, 282)`; Spain = 772, England = 768. UI work starts with the Taste Skill v1 invocation line in `CLAUDE.md` and ends with `make design-check`.

**Interfaces this plan consumes (from PLAN-analytics-findings):**
- `Finding`: `id, category, severity, title, detail, implication, metric_keys, evidence, confidence`.
- `build_report(...)` returns four sections `how_they_play`, `where_they_hurt_you`, `where_to_hurt_them`, `caveats`, each a list of `{"text", "finding_ids"}`.
- `/api/teams/{id}/profile`, `/findings`, `/players`, `/report`.

---

## 1. Goal

1. A local Mistral model served by `llama-server`, started with `make llm`, swappable by one environment variable.
2. **A grounded report**: the three analytical sections of the report rewritten by the model in a coach's voice, where every line cites finding IDs, every number is checked against the cited findings, and any section that fails falls back to the rule-based text.
3. **A playbook with retrieval (the RAG part)**: short tactical notes, retrieved per report and cited as `P01`... next to the findings.
4. **"Ask the analyst"**: a question box that maps a question to one of eight fixed query types, runs the query in the backend, and has the model phrase the result.
5. **Feedback logging**: thumbs up or down per line, stored with the prompt and output, as raw material for later fine-tuning.

The design principle from the first architecture chat holds: **the model never computes and never retrieves match data. It selects, orders and phrases facts it is handed.**

Out of scope: fine-tuning, tool calling, multi-turn chat memory, languages other than English, vision input, any hosted API by default, the halftime insight (it already has fixed sentences).

---

## 2. Model and runtime decisions

### 2.1 Which Mistral model

| Model | Licence | Q4_K_M file size | Role here |
|---|---|---|---|
| **Ministral 3 8B Instruct (2512)** | Apache 2.0 | 5.20 GB | **Default.** Fits a 16 GB machine with room for the app |
| Ministral 3 3B Instruct (2512) | Apache 2.0 | 2.15 GB | For 8 GB machines; expect weaker wording and more fallbacks |
| Ministral 3 14B Instruct (2512) | Apache 2.0 | not checked | Optional upgrade on 32 GB machines |
| Mistral Small 4 (2603) | Apache 2.0 | far larger (119B mixture-of-experts) | Not a "small" model in the local sense; ignore |
| Ministral 8B (2410), the older one | **Mistral Research Licence** | about 5 GB | **Do not use.** Research-only licence, wrong for a product |

Pinned source for the default: Hugging Face repository `bartowski/mistralai_Ministral-3-8B-Instruct-2512-GGUF`, file `mistralai_Ministral-3-8B-Instruct-2512-Q4_K_M.gguf`. Mistral also publishes `mistralai/Ministral-3-8B-Instruct-2512-GGUF`; the executor may switch to it after confirming it has a `Q4_K_M` file.

Use the **Instruct** variant, not the **Reasoning** variant: reasoning models emit a thinking phase that costs CPU time and complicates constrained output.

### 2.2 Runtime: `llama-server`

- Install: `brew install llama.cpp` on macOS and Linux, or a release binary from `github.com/ggml-org/llama.cpp/releases`. Record the installed build number in the README.
- Command (goes in the Makefile as `llm`):

```
llama-server -hf $(SCOUTIQ_LLM_REPO):$(SCOUTIQ_LLM_QUANT) --no-mmproj \
  --host 127.0.0.1 --port 8081 -c 8192 -np 1 --alias scoutiq-llm
```

with defaults `SCOUTIQ_LLM_REPO=bartowski/mistralai_Ministral-3-8B-Instruct-2512-GGUF` and `SCOUTIQ_LLM_QUANT=Q4_K_M`. The first run downloads the file into the llama.cpp cache (override with `LLAMA_CACHE=./models`); later runs can add `--offline`.
- The backend talks to it over the OpenAI-compatible `POST /v1/chat/completions` with plain `httpx`. No SDK.
- Constrained output uses the OpenAI wrapper form, which `llama-server` accepts and which keeps the code portable to other servers:

```json
"response_format": {"type": "json_schema",
                    "json_schema": {"name": "section", "strict": true, "schema": { ... }}}
```

- Sampling for every call: `temperature 0.2`, `seed 7`, `max_tokens 400`, `stream false`. (The server default temperature is 0.8, too loose for this job. Check the model card for Mistral's own recommended temperature and prefer it if lower.)
- Environment variables (add to `.env.example`): `SCOUTIQ_LLM_URL=http://127.0.0.1:8081`, `SCOUTIQ_LLM_MODEL=scoutiq-llm`, `SCOUTIQ_LLM_API_KEY=` (empty), `SCOUTIQ_LLM_TIMEOUT=180`.
- **Hosted option, off by default.** Because the client is OpenAI-compatible, pointing `SCOUTIQ_LLM_URL` at Mistral's API with a key would work. That sends findings off the machine, which contradicts "local-first", so the README must say so and the status endpoint must report `"local": false`.

### 2.3 Memory budget on a 16 GB machine

| Component | RAM (approximate) |
|---|---|
| Ministral 3 8B Q4_K_M | 5.2 GB |
| Context cache at 8k tokens | about 1 GB |
| Embedding model (bge-small, in the backend process) | about 0.2 GB |
| FastAPI, DuckDB, browser | about 3 GB |

### 2.4 Why the report is generated section by section

Three small calls (one per analytical section) instead of one large call, because:
- each call returns a complete, valid JSON object, so nothing has to parse half-written JSON;
- the UI can show each section as it finishes, which matters when a section takes tens of seconds on a CPU;
- a failed section falls back alone; the others keep the model's wording;
- the shared part of the prompt comes first, so the server's prompt cache reuses it for calls two and three.

The fourth section, `caveats`, is **never** sent to the model. Sample size and confidence statements stay rule-based.

---

## 3. Files to touch

### Backend

| File | New/edit | Purpose |
|---|---|---|
| `.env.example`, `.gitignore`, `Makefile`, `README.md` | edit | variables above; ignore `models/`; targets `llm`, `playbook-index`, `llm-eval` |
| `backend/pyproject.toml` | edit | add `sqlite-vec>=0.1.9`, `fastembed>=0.9`; pytest marker `llm: needs a running llama-server` |
| `backend/scoutiq/llm/__init__.py` | new | empty |
| `backend/scoutiq/llm/client.py` | new | `LLMClient` protocol, `LlamaServerClient`, `FakeClient` (tests) |
| `backend/scoutiq/llm/db.py` | new | SQLite helper for `data/app.db` (WAL, one connection per thread) and table creation |
| `backend/scoutiq/llm/schemas.py` | new | schema builders (section 5.2) |
| `backend/scoutiq/llm/grounding.py` | new | validator (section 5.1) |
| `backend/scoutiq/llm/prompts.py` | new | prompt text, `PROMPT_VERSION` |
| `backend/scoutiq/llm/playbook.py` | new | load notes, lint, index, retrieve |
| `backend/scoutiq/llm/embedder.py` | new | `Embedder` protocol, `FastEmbedEmbedder`, `HashEmbedder` (tests) |
| `backend/scoutiq/llm/report.py` | new | grounded report orchestration, cache |
| `backend/scoutiq/llm/ask.py` | new | intents, routing, phrasing |
| `backend/scoutiq/api/routers/llm.py` | new | endpoints |
| `backend/scoutiq/api/main.py` | edit | include router |
| `backend/playbook/P01.md` ... `P18.md` | new | notes (section 4.3) |
| `backend/scripts/llm_bench.py`, `backend/scripts/llm_eval.py` | new | measure speed; measure validation pass rate |
| `backend/tests/test_grounding.py`, `test_schemas.py`, `test_playbook.py`, `test_llm_report.py`, `test_ask.py` | new | offline |
| `backend/tests/test_llm_live.py` | new | marked `llm` |

### Frontend

| File | New/edit | Purpose |
|---|---|---|
| `frontend/src/api/llm.ts` | new | types, `useLlmStatus`, `useGroundedReport` (EventSource), `useAsk`, `sendFeedback` |
| `frontend/src/pages/hub/ReportTab.tsx` | edit | wording switch, streamed sections, citation chips, feedback |
| `frontend/src/pages/hub/AskTab.tsx` | new | question box |
| `frontend/src/pages/hub/Hub.tsx` | edit | add the ASK tab after REPORT |
| `frontend/src/components/llm/{CitationChips,PlaybookNote,LineFeedback,ModelStatus}.tsx` | new | parts |

---

## 4. Design

### 4.1 Client (`client.py`)

```python
class LLMClient(Protocol):
    def health(self) -> dict            # {"ok": bool, "state": "ready"|"loading"|"down", "model": str|None}
    def complete_json(self, system: str, user: str, schema: dict, max_tokens: int = 400) -> dict
```

- `health()`: `GET {url}/health`. HTTP 200 means ready; **HTTP 503 with body message "Loading model" means loading, not down**; connection errors mean down.
- `complete_json()` posts the request from 2.2, reads `choices[0].message.content`, and `json.loads` it. Raise `LLMError` on timeout, non-200, empty content or invalid JSON (the grammar makes invalid JSON rare, but `max_tokens` can cut an object short: check `finish_reason == "stop"` and treat `"length"` as an error).
- A module-level `threading.Lock` serialises calls (the server runs one slot). A caller that cannot get the lock within 1 second gets `LLMBusy`, which the API turns into HTTP 409 "The model is busy with another report."
- `FakeClient(responses: list[dict | Exception])` returns scripted results in order and records the prompts it was given.

### 4.2 Storage (`data/app.db`, tables created on first use)

| Table | Columns |
|---|---|
| `llm_report` | `cache_key TEXT PRIMARY KEY, team_id INT, created_at REAL, model TEXT, prompt_version TEXT, payload TEXT` |
| `llm_log` | `id INTEGER PRIMARY KEY, created_at REAL, kind TEXT, cache_key TEXT, section TEXT, attempt INT, system TEXT, user TEXT, output TEXT, errors TEXT, seconds REAL` |
| `llm_feedback` | `id INTEGER PRIMARY KEY, created_at REAL, cache_key TEXT, section TEXT, line_index INT, rating INT, comment TEXT` |
| `playbook_note` | `note_id TEXT PRIMARY KEY, title TEXT, applies_to TEXT, body TEXT, sha TEXT` |
| `playbook_meta` | `key TEXT PRIMARY KEY, value TEXT` (holds `embed_model`, `embed_dim`) |
| `playbook_vec` | virtual table, see 4.4 |

`cache_key` = SHA-256 of the JSON of `[model, PROMPT_VERSION, findings (full objects), retrieved note IDs and their sha, sample]`. Any change to data, sample, prompt, playbook or model yields a new key.

### 4.3 Playbook (`backend/playbook/*.md`)

Each note is a Markdown file with frontmatter:

```markdown
---
id: P01
title: Playing through a high press
applies_to: [F01, F03]
---
(80 to 150 words of plain advice.)
```

Rules, enforced by `playbook.lint()` and a test: unique IDs matching `P\d{2}`; body 60 to 160 words; **no digits anywhere in the body** (write "back five", not "5-3-2"), which keeps the number check simple; `applies_to` lists only IDs F01 to F19.

Write these 18 notes. The key points are the content; expand each into prose without adding numbers.

| ID | Title | applies_to | Key points |
|---|---|---|---|
| P01 | Playing through a high press | F01, F03 | Goalkeeper as an extra passer; a deeper midfielder between the centre-backs; one direct outlet to a target or a runner in behind so the press cannot commit fully |
| P02 | Going over a high press | F01, F03 | Long diagonal to the far-side full-back or winger; win the second ball with a compact midfield; do it early to push their line back |
| P03 | Breaking a passive mid or low block | F02, F16 | Patience and quick switches; full-backs high and wide; runs from midfield beyond the striker; shots from the edge to draw the block out |
| P04 | Rest defence against a counter-attacking side | F16, F06 | Keep two centre-backs and a holding midfielder behind the ball; counter-press the first pass; foul early and high if beaten |
| P05 | Defending a direct side | F06, F04 | Drop the line a few yards; centre-back attacks the first ball, the other covers; midfielders face the second ball, not the first |
| P06 | Contesting long goal kicks | F04 | Put the best header on their target; crowd the landing zone; a quick outlet once the ball is won because their shape is stretched |
| P07 | Pressing short goal kicks | F05 | Trigger on the pass to the centre-back; force play to the weaker side; block the pivot; keep the far side covered against the switch |
| P08 | Protecting the flank they overload | F07 | Winger tracks the full-back; nearest midfielder shifts across; show them inside toward cover or outside toward the line as a team, not as individuals |
| P09 | Attacking the flank they leave | F07 | Their full-back on the strong side is high; win the ball and play quickly into the space behind him; a forward drifts to that channel |
| P10 | Defending crosses | F08 | Stop the cross at source first; centre-backs mark touch-tight in the box; far-post cover from the opposite full-back; goalkeeper starting position |
| P11 | Limiting a side that creates a lot | F09, F15 | Stay compact between the lines; deny the pass into the playmaker's feet; accept wide possession; keep fouls away from the box |
| P12 | Facing a side that creates little | F10 | Do not over-commit to defending; push full-backs on; the risk is a set piece or a mistake, so manage those |
| P13 | Hurting a side that concedes chances | F11 | Commit an extra runner; shoot when the chance is there; target the zone their conceded shots come from (see the chart) |
| P14 | Scoring against a tight defence | F12 | Set pieces and transitions matter most; rehearse two routines; move the ball fast after regains before they are set |
| P15 | Defending their set pieces | F13 | Avoid cheap fouls in the final third; assign the best markers to their main targets; a player on the edge of the box for the second ball |
| P16 | Attacking their set pieces | F14 | Vary delivery between near and far post; block and screen runs; short options to pull markers out |
| P17 | Preparing for a settled or a changing shape | F17, F18 | Settled shape: drill the specific match-ups. Changing shape: prepare triggers for both, and name who communicates the switch on the pitch |
| P18 | Dealing with a single creative hub | F19 | Deny him the ball rather than chase him; a screening midfielder in his zone; when he drifts, pass him on rather than follow |

Every note ends with the same sentence: "General coaching guidance, not derived from this opponent's data." The UI repeats this distinction: findings are data, playbook notes are advice.

### 4.4 Retrieval (`playbook.py`, `embedder.py`)

- `Embedder` protocol: `name: str`, `dim: int`, `embed_passages(list[str]) -> list[list[float]]`, `embed_query(str) -> list[float]`.
- `FastEmbedEmbedder`: `fastembed.TextEmbedding("BAAI/bge-small-en-v1.5")` (384 dimensions, about 67 MB, CPU, downloaded once). Use `passage_embed` for notes and `query_embed` for queries (both exist in 0.9.1) so the model's query prefix is applied. Create it lazily on first use, not at import.
- `HashEmbedder` (tests): a deterministic 32-dimension vector from token hashes. No downloads.
- `index(embedder)` (run by `make playbook-index` and automatically when the table is empty or `playbook_meta` disagrees with the embedder): lint, upsert `playbook_note`, drop and recreate the vector table with the embedder's dimension, insert all vectors.

Verified `sqlite-vec` usage:

```python
import sqlite3, sqlite_vec
from sqlite_vec import serialize_float32
db.enable_load_extension(True); sqlite_vec.load(db); db.enable_load_extension(False)
db.execute("CREATE VIRTUAL TABLE playbook_vec USING vec0("
           "note_rowid INTEGER PRIMARY KEY, embedding float[384] distance_metric=cosine)")
db.execute("INSERT INTO playbook_vec(note_rowid, embedding) VALUES (?, ?)", (n, serialize_float32(vec)))
rows = db.execute("SELECT note_rowid, distance FROM playbook_vec "
                  "WHERE embedding MATCH ? AND k = ? ORDER BY distance",
                  (serialize_float32(qvec), 6)).fetchall()
```

(`note_rowid` is the integer part of the note ID: P07 is 7.)

- `retrieve(findings, k=4) -> list[Note]`, a **hybrid**:
  1. **Tag match first.** Notes whose `applies_to` contains any fired finding ID, ordered by the best (first) position of a matching finding in the already-sorted findings list.
  2. **Vector fill.** If fewer than `k`, embed the query `"; ".join(f.title + ". " + f.implication for f in findings[:6])` and add nearest notes not already chosen, skipping any with cosine distance above 0.6.
  3. Return at most `k`. With no findings, return an empty list.

Be clear about what the vector part buys: with 18 curated notes the tags do nearly all the work. Vectors start to matter when coaches add their own notes and past reports without tags, which is the intended growth path (the loader accepts notes with an empty `applies_to`).

### 4.5 Grounded report (`report.py`)

`generate(team_id, scope_params, refresh=False) -> Iterator[event]`:

1. Load profile, findings, players, and the rule-based report. Compute `notes = retrieve(findings)` and the `cache_key`. If cached and not `refresh`, yield the stored sections and stop.
2. If `client.health()` is not ready, or there are **zero findings**, yield every section from the rule-based report with `source: "rule_based"` and a `reason`, and stop. Never call the model with nothing to say.
3. For each of `how_they_play`, `where_they_hurt_you`, `where_to_hurt_them`:
   - `allowed` = the finding IDs appearing in that section of the rule-based report. If empty, emit the rule-based line and continue.
   - Build the schema with `section_schema(allowed, note_ids)` and the prompt (4.6); call `complete_json`.
   - Validate every line (5.1). If there are errors, call once more with the errors appended (4.6). If the second attempt also fails, **or** any `LLMError` occurs, use the rule-based lines for this section.
   - Log every attempt to `llm_log`. Yield `{"section", "lines", "source": "model"|"rule_based", "attempts", "seconds"}`.
4. Yield `caveats` from the rule-based report unchanged, then `done` with `cache_key`, model name and total seconds. Store the payload in `llm_report`.

A line that passes is `{"text", "finding_ids", "note_ids"}`. The model may only use notes in lines where it also cites a finding, so advice is always anchored to evidence.

### 4.6 Prompts (`prompts.py`, `PROMPT_VERSION = "2026-11-a"`)

System message, verbatim:

```
You are an assistant coach writing a short opponent briefing for the head coach.
You are given FINDINGS (facts computed from match data, each with an ID) and
PLAYBOOK NOTES (general coaching advice, each with an ID).
Rules:
1. Use only facts stated in the FINDINGS. Never add a fact, a statistic, a player or a formation.
2. Copy numbers exactly as written in the finding you cite. Write numbers as digits.
3. Every line must cite at least one finding in finding_ids. Do not write IDs inside the text.
4. You may use a PLAYBOOK NOTE to suggest what to do. Cite it in note_ids. Do not present advice as a fact about the opponent.
5. One or two sentences per line. Plain football language. No hype, no hedging words, no greetings.
6. If the sample confidence is low, do not strengthen the claims.
Answer with JSON only: {"lines": [{"text": "...", "finding_ids": ["F07"], "note_ids": ["P08"]}]}
```

User message layout (shared prefix first, the section instruction last):

```
OPPONENT: Spain. SAMPLE: 7 matches. CONFIDENCE: medium.

FINDINGS
F07 | attack | notable | Attacks down the left | 46% of final-third entries come down their left, 34% down the right. | Double up on your right side.
F18 | shape | ...

PLAYBOOK NOTES
P08 | Protecting the flank they overload | (note body)

SECTION: Where they hurt you.
Write 1 to 4 lines. You may cite only these findings: F07, F09.
```

(The IDs shown are illustrative; the real lists come from the data.)

The schema is **not** shown to the model by the server, which is why the example shape is the last line of the system message. Retry message appended as a further user turn: `Your previous answer was rejected: line 2 uses the number 60, which is not in finding F07. Rewrite the whole answer.` (one sentence per error, generated from the error codes).

### 4.7 Ask the analyst (`ask.py`)

Two model calls with a deterministic query between them.

**Call 1, routing.** Schema: `{"intent": enum, "metric_key": enum or "", "category": enum or "", "other_team": enum or ""}` where the enums are the eight intents, the metric catalogue keys, the eight finding categories, and the team names of this competition-season. The prompt lists each intent with one example question.

| Intent | Backend action | Facts produced |
|---|---|---|
| `overview` | top 5 findings | one fact per finding |
| `findings_by_category` | findings filtered by `category` | one per finding |
| `metric_value` | profile metric `metric_key` | value, competition mean, rank |
| `compare_team` | the same metric (or the six header metrics) for `other_team` | one fact per metric with both values |
| `key_players` | top 3 players by npxG + xA per 90 with 180+ minutes | one per player |
| `formations` | `charts/formations` | starts per formation, shape changes |
| `set_pieces` | `sp_xg_p90`, `sp_xga_p90`, F13/F14 if fired | one per metric or finding |
| `unsupported` | none | none |

Each fact is a sentence built by a template in Python with an ID `Q01`, `Q02`... and the numbers formatted with the catalogue's decimals. If routing returns a parameter that the intent needs but leaves empty (for example `metric_value` with no `metric_key`), treat it as `unsupported`.

**Call 2, phrasing.** Same system rules, with FACTS instead of FINDINGS, schema `{"lines": [{"text", "fact_ids"}]}` (1 to 3 lines), validated by the same validator against the cited facts. On failure after one retry, return the fact sentences themselves.

`unsupported` returns a fixed reply without a second call: "I can answer questions about this opponent's style, a specific metric, a comparison with another team in this competition, key players, formations and set pieces."

The response always includes the facts, so the UI shows what the answer was built from.

### 4.8 API (`routers/llm.py`)

| Endpoint | Returns |
|---|---|
| `GET /api/llm/status` | `{"state": "ready"|"loading"|"down", "model", "local": bool, "playbook_notes": int, "embedder": str}` |
| `GET /api/teams/{team_id}/report/grounded` (same sample params as `/report`, plus `refresh`) | SSE: `event: section` per section, then `event: done`; a keep-alive comment every 10 s; stops when the client disconnects |
| `POST /api/teams/{team_id}/ask` body `{"question": str (max 300 chars), ...sample params}` | `{"intent", "lines": [{"text","fact_ids"}], "facts": [{"id","text"}], "source": "model"|"rule_based"}` |
| `GET /api/playbook/{note_id}` | `{"id","title","applies_to","body"}` |
| `POST /api/llm/feedback` body `{"cache_key","section","line_index","rating": 1|-1,"comment"?}` | `{"ok": true}` |

The model call is blocking, so run it with `run_in_threadpool` inside the SSE generator.

### 4.9 Frontend

- **Report tab.** A `Segmented` control "Rule-based / Model wording"; the model option is disabled with the reason from `/api/llm/status` when the state is not `ready` ("Start the model with `make llm`" or "Model is loading"). In model mode each section shows a `Skeleton` and an elapsed-seconds counter until its event arrives. Each line is followed by `CitationChips`: finding IDs (click selects the finding exactly as the rail does) and playbook IDs (click opens `PlaybookNote` in a popover with the note text and its "general guidance" sentence). A section that fell back carries a `Tag tone="neutral"` "Rule-based wording". Under the report, one line of `text-xs text-ink-3`: "Wording by a local language model ({model}). Every number is checked against the cited findings." `LineFeedback` is two quiet icon buttons per line with `aria-pressed`.
- **Ask tab.** A single-line input with a 300-character limit, four example questions as `Button variant="quiet"`, the answer lines, then "Built from:" and the fact sentences in `text-sm text-ink-2`. One question at a time; no chat history.
- Design constraints from the detector: no animated typing cursor (`blinking-cursor`), no gradient or glow to signal "AI" (`ai-color-palette`, `dark-glow`), no sparkle iconography. The model's text looks like the rest of the report.
- The print stylesheet prints whichever wording is on screen, including the disclaimer line.

---

## 5. Reference code (tested on 2026-11-16, use as is)

### 5.1 `grounding.py`

```python
import re

ID = re.compile(r"\b[FPQ]\d{2}\b")
NUM = re.compile(r"(?<![A-Za-z\d.,-])\d+(?:[.,]\d+)?(?:-\d+)*")
ALWAYS_ALLOWED_NUMBERS = {"90"}                      # "per 90"
WORD = re.compile(r"[A-Z][\w'’-]+")
FOOTBALL_TERMS = {"PPDA", "xG", "npxG", "xA", "VAR"}  # capitalised terms that are not names
STRIP = ".,;:()\"'"


def numbers_in(text: str) -> set[str]:
    text = ID.sub(" ", text)
    return {m.group(0).replace(",", ".") for m in NUM.finditer(text)}


def allowed_numbers(sources: list[str], sample_matches: int) -> set[str]:
    allowed = set(ALWAYS_ALLOWED_NUMBERS) | {str(sample_matches)}
    for s in sources:
        allowed |= numbers_in(s)
    for a in list(allowed):                          # 46.5 may be quoted as 46 or 47
        if re.fullmatch(r"\d+\.\d+", a):
            v = float(a)
            allowed |= {str(int(v)), str(int(v + 0.5))}
    return allowed


def names_in(text: str) -> set[str]:
    out = set()
    for sent in re.split(r"(?<=[.!?:])\s+", text):
        for w in sent.split()[1:]:                   # the sentence-initial word is capitalised anyway
            w = w.strip(STRIP)
            if WORD.fullmatch(w) and not ID.fullmatch(w):
                out.add(w)
    return out


def validate_line(line: dict, sources_by_id: dict[str, str], note_ids: set[str],
                  sample_matches: int, team_words: set[str], id_key: str = "finding_ids") -> list[str]:
    """sources_by_id maps a finding or fact ID to its full source text."""
    errs = []
    cited = line.get(id_key, [])
    if not cited:
        errs.append("no_citation")
    errs += [f"unknown_id:{i}" for i in cited if i not in sources_by_id]
    errs += [f"unknown_id:{i}" for i in line.get("note_ids", []) if i not in note_ids]
    sources = [sources_by_id[i] for i in cited if i in sources_by_id]
    bad_numbers = numbers_in(line["text"]) - allowed_numbers(sources, sample_matches)
    errs += [f"number:{n}" for n in sorted(bad_numbers)]
    source_words = {w.strip(STRIP) for s in sources for w in s.split()}
    bad_names = names_in(line["text"]) - team_words - source_words - FOOTBALL_TERMS
    errs += [f"name:{n}" for n in sorted(bad_names)]
    errs += [f"id_in_text:{i}" for i in sorted(set(ID.findall(line["text"])))]
    return errs
```

- A finding's source text is `title + " " + detail + " " + implication`.
- `team_words` = every word of every team name in the competition-season. A player's name is allowed only when it appears in the source text of a finding cited **on that line** (tested: "Stop Lamine Yamal early." citing F07 is rejected, citing F19 it passes). This stops the model attaching a real squad member to a claim with no evidence.
- Numbers are checked **against the findings cited by that line**, not against all findings. A correct number attached to the wrong finding is still an error, because the chip would point the coach at the wrong chart.

### 5.2 `schemas.py`

```python
def section_schema(finding_ids, note_ids, max_lines=4, id_key="finding_ids") -> dict:
    note_items = {"type": "string", "enum": sorted(note_ids)} if note_ids else {"type": "string", "enum": [""]}
    item = {
        "type": "object", "additionalProperties": False,
        "required": ["text", id_key, "note_ids"],
        "properties": {
            "text": {"type": "string", "minLength": 20, "maxLength": 280},
            id_key: {"type": "array", "minItems": 1, "maxItems": 3,
                     "items": {"type": "string", "enum": sorted(finding_ids)}},
            "note_ids": {"type": "array", "maxItems": 2, "items": note_items},
        },
    }
    return {"type": "object", "additionalProperties": False, "required": ["lines"],
            "properties": {"lines": {"type": "array", "minItems": 1, "maxItems": max_lines, "items": item}}}
```

The `enum` of IDs is rebuilt for every call from the findings that are actually present, so the grammar makes it impossible for the model to cite an ID that does not exist. The validator still checks IDs, because a different server or a future change may not enforce the schema.

---

## 6. Implementation order

**Step 1. Grounding and schemas.** Paste section 5; write `test_grounding.py` and `test_schemas.py` (8.1). No model needed.

**Step 2. Storage and client.** `db.py`, `client.py` with `FakeClient`. Test `health()` mapping with `httpx.MockTransport` (200, 503 loading, connection error).

**Step 3. Playbook.** Write the 18 notes; `lint`; `HashEmbedder`; `index`; `retrieve`. Tests in 8.1.

**Step 4. Grounded report with the fake client.** `report.py`, `prompts.py`. Tests in 8.1 cover pass, retry-then-pass, retry-then-fallback, server down, zero findings, cache hit.

**Step 5. Ask with the fake client.** `ask.py` and tests.

**Step 6. API.** Router, SSE, feedback. `curl -N` the grounded endpoint with the model down: four `section` events all `rule_based`, then `done`.

**Step 7. Real model.** Install `llama-server`; `make llm`; wait for `/health` to return 200. Run `scripts/llm_bench.py`: one section prompt, three times; print prompt tokens, output tokens, tokens per second, seconds. Write the numbers and the machine description into the README's "Local model" section.

**Step 8. Real embedder.** `make playbook-index` with `FastEmbedEmbedder`; confirm `playbook_meta` says 384.

**Step 9. Evaluation.** `make llm-eval` runs the grounded report for all 24 Euro 2024 teams and writes `data/llm_eval.json`: per section, first-attempt pass, pass after retry, fallback, seconds; plus the ten most common validator errors. **Target:** at least 80% of sections use the model's wording (pass within one retry). If the result is lower, apply in this order and re-run: (a) read the error list and fix prompt wording for the commonest error; (b) add capitalised football terms the name check wrongly rejects to `FOOTBALL_TERMS`; (c) try `Q5_K_M` (6.06 GB); (d) try the 14B model. Never loosen the number check to raise the score. Bump `PROMPT_VERSION` on every prompt change.

**Step 10. Frontend.** Report tab changes, Ask tab, status handling. Start with the Taste Skill v1 line; finish with `make design-check` extended to the Report and Ask tabs, then `/impeccable critique the report tab`.

**Step 11. README.** Sections: installing `llama-server`; choosing a model (table 2.1); what the model does and does not do; the measured numbers from steps 7 and 9; how to add a playbook note; "the app works without the model".

---

## 7. Edge cases found while exploring (a weaker model will miss these)

**M1. The obvious "Ministral 8B" is the wrong one.** The 2024 release (`Ministral-8B-Instruct-2410`) is under the Mistral Research Licence, and most search results and older tutorials point at it. The Apache 2.0 one is **Ministral 3 8B, release 2512**. Check the licence field of whatever repository is used.

**M2. The server does not show the schema to the model.** The llama.cpp grammar documentation states the JSON schema only constrains output and is not injected into the prompt. Without the shape described in the system message, the model is forced into fields it was never told about and fills them with noise.

**M3. Pydantic-generated schemas break.** `model_json_schema()` emits `$defs` and `$ref`; the grammar converter's known limitations include "nested `$ref`s are broken" and "unsupported features are skipped silently". Build schemas as plain dicts (5.2) and assert in a test that the serialised schema contains no `$ref`.

**M4. Embeddings and chat cannot share one `llama-server`.** The `--embeddings` flag restricts the server to embedding use. That is why the embedder runs in-process with `fastembed` instead of a second server.

**M5. Do not assume port 8080.** The current README lists a different default port than older versions and tutorials. Always pass `--port 8081` and read `SCOUTIQ_LLM_URL`.

**M6. `-hf` also downloads a vision projector.** Ministral 3 accepts images, and `-hf` fetches the projector file automatically when one exists. `--no-mmproj` avoids the extra download and memory.

**M7. "Loading" is not "down".** While the 5 GB file loads, `/health` returns 503 with "Loading model". Reporting that as an error makes users restart a server that was about to be ready.

**M8. Truncated JSON.** With `max_tokens` too low the grammar-constrained output stops mid-object and fails to parse. Check `finish_reason`; four lines of 280 characters need roughly 350 tokens including JSON syntax.

**M9. A right number on the wrong citation.** "About 38% of their threat comes through one player" citing F07 passes a global number check and fails the per-line check (tested). Per-line is the correct rule.

**M10. Formations are numbers too.** "4-4-2" must be rejected when the finding says 4-2-3-1 and 4-3-3. The number pattern captures hyphenated digit groups as one token (tested), so formations are compared whole.

**M11. Things that look like numbers or names but are not.** "U21" and "F07" must not yield stray numbers (tested); "PPDA" and "xG" are capitalised but not names (hence `FOOTBALL_TERMS`). The check also has known gaps: it does not catch spelled-out numbers ("two thirds") and it cannot catch an invented qualitative claim ("weak in the air"). State both gaps in the README; the prompt rules and the feedback log are the mitigations, and step 9's report should be read by a human once.

**M12. Decimal commas.** The model may write "1,33". The validator normalises commas to points (tested), which also means "10,000" becomes "10.000" and is rejected unless a finding contains it. That is the desired behaviour here.

**M13. Empty note list.** A JSON-schema `enum` cannot be empty. When no notes were retrieved the items schema allows only the empty string, combined with `maxItems`; strip empty strings from `note_ids` after parsing.

**M14. Sections with nothing to say.** If a section has no findings, do not call the model: with an empty `enum` it cannot comply and will write filler. Use the rule-based line "Nothing stands out from the competition average in this sample."

**M15. Low-confidence samples.** With "Last 3" the findings are weaker but the model's prose is just as fluent. Pass `CONFIDENCE: low` in the prompt, keep the rule-based caveats section, and keep the warning tag in the header.

**M16. The cache must include the sample and the playbook.** Keying on team alone returns the full-season wording for "Last 3", and editing a note would not change old reports.

**M17. One slot, two tabs.** Two browser tabs requesting reports would interleave on a single-slot server and double every wait. The lock and the 409 make this visible instead of slow.

**M18. Client disconnects.** A CPU generation cannot be cancelled cheaply mid-call, but the generator must stop **between** sections when the browser has gone, or a closed tab still costs two more calls.

**M19. `sqlite3` without extension loading.** Some Python builds (notably the system Python on macOS) are compiled without `enable_load_extension`. At startup, test for the attribute; if it is missing, skip `sqlite-vec` and compute cosine similarity in Python over the stored vectors (18 to a few hundred notes is instant). Log one line saying which path is active.

**M20. Changing the embedding model silently corrupts search.** Vectors of different dimensions or models are not comparable. `playbook_meta` stores the embedder name and dimension; a mismatch triggers a full re-index.

**M21. First-run downloads.** Both the model (5.2 GB) and the embedder (about 67 MB) download on first use and need internet once. Afterwards the app is offline-capable. The status endpoint and README must say this, or the first report appears to hang.

**M22. Text in the prompt is data.** Team names, player names and (later) coach-written notes go into the prompt. Never include user-typed questions in the system message; the routing call's output is enum-constrained, so a question cannot redirect the backend to an arbitrary action.

**M23. Tests must not need the model.** Everything except `test_llm_live.py` runs on `FakeClient` and `HashEmbedder`. The `llm` marker is skipped automatically when `/health` is unreachable.

**M24. Do not "improve" the deterministic report.** It is the fallback and the comparison baseline. This plan adds a second wording next to it and changes nothing in `findings/report.py`.

---

## 8. Tests and acceptance criteria

### 8.1 Offline tests (`make test`, no model, no downloads)

**Validator** (these exact cases were run; expected error lists shown). Findings: F07 "Attacks down the left / 46% of final-third entries come down their left, 34% down the right. / Double up on your right side."; F18 "Changes shape / Used 2 starting formations in 7 matches: 4-2-3-1 (5), 4-3-3 (2)."; F19 "Threat runs through Lamine Yamal / 38% of their chance output involves Lamine Yamal." Sample 7 matches; `team_words` Spain, England; note P03 retrieved. (F19 is a made-up fixture for this test, not a real Spain finding.)

| Line text, cited IDs | Expected errors |
|---|---|
| "Spain send 46% of their entries down the left, so double up on your right side." F07, P03 | none |
| "They moved between 4-2-3-1 and 4-3-3 over 7 matches." F18 | none |
| "Spain hold 60% of the ball and press with a PPDA of 9.5." F07 | `number:60`, `number:9.5` |
| "About 38% of their threat comes through one player." F07 | `number:38` |
| "Stop Lamine Yamal and Pedri early." F19 | `name:Pedri` |
| "Stop Lamine Yamal early." F07 | `name:Lamine`, `name:Yamal` |
| "They line up 4-4-2." F18 | `number:4-4-2` |
| "As F07 shows, they attack the left side heavily." F07 | `id_in_text:F07` |
| "Their U21 graduates press in the 2nd phase." F07 | `number:2`, `name:U21` |

Also: a line with empty `finding_ids` gives `no_citation`; citing F99 and P77 gives `unknown_id:F99`, `unknown_id:P77`.

**Schemas:** the serialised schema contains no `$ref`; the ID enum equals the input IDs sorted; with no notes the note enum is `[""]`.

**Playbook:** 18 notes load; lint rejects a note containing a digit, a duplicate ID, a body of 30 words, and an `applies_to` of `F99`; `retrieve` for findings [F07, F04] returns exactly [P08, P09, P05, P06], all by tag, with no vector query made; with zero findings it returns an empty list; changing the embedder name triggers a re-index.

**Report orchestration (FakeClient):**
- valid first answer: section `source == "model"`, `attempts == 1`;
- invalid then valid: `attempts == 2`, and the second prompt contains the rejection sentence;
- invalid twice: `source == "rule_based"`, text identical to `/report`;
- `LLMError` on call one: that section rule-based, later sections still attempted;
- health down: zero model calls, all sections rule-based with a reason;
- zero findings: zero model calls;
- second request with the same inputs: zero model calls (cache); `refresh=1` calls again;
- `caveats` never reaches the client in any case.

**Ask (FakeClient):** each intent produces the documented facts for Spain; `metric_value` with an empty `metric_key` becomes `unsupported`; a failing phrasing call returns the fact sentences with `source == "rule_based"`.

### 8.2 Live tests (marked `llm`, need `make llm`)

- `complete_json` with `section_schema({"F07"}, set())` returns an object whose only cited ID is F07.
- The grounded report for Spain returns four sections, and **every** line of every model-sourced section passes `validate_line` when re-checked by the test.

### 8.3 Manual acceptance

1. With the model **not** running: the Report tab works exactly as before; the "Model wording" option is disabled and explains how to start the model; `curl -s localhost:8000/api/llm/status` shows `"state": "down"`.
2. `make llm` on a fresh machine downloads one file of about 5.2 GB. While it loads, the status reads `loading`, not `down`.
3. `make playbook-index` reports 18 notes and dimension 384.
4. Open Spain's Report tab and choose "Model wording". Sections appear one at a time with an elapsed counter. The header still reads 7 matches, confidence medium.
5. Read the result against the findings rail: every number in the text appears in a finding cited on that line. Clicking a finding chip selects that finding and its chart; clicking a playbook chip shows a note ending with "General coaching guidance, not derived from this opponent's data."
6. Reload the page: the same wording appears immediately (cache). Switch the sample to Last 3: a new report is generated and the confidence shown is low.
7. Stop `llama-server` in the middle of a generation: the remaining sections arrive as rule-based wording with the "Rule-based wording" tag, and nothing breaks.
8. Ask tab, "What is their PPDA?": the answer cites facts, and the "Built from" list shows PPDA 11.0 for Spain. "Compare them with England on PPDA" shows 11.0 against 17.7. "What is the weather in Berlin?" returns the fixed list of supported topics.
9. Give one thumbs-down with a comment; `sqlite3 data/app.db "select section, line_index, rating, comment from llm_feedback"` shows the row, and `llm_log` holds the prompt and output for that report.
10. `data/llm_eval.json` exists after `make llm-eval`, and the README states the measured share of sections using model wording, the median seconds per report, and the machine it was measured on.
11. Open two tabs and request two different reports at once: one proceeds, the other shows "The model is busy with another report."
12. Disconnect from the internet after the first successful run: reports and questions still work.
13. `make test`, `npm test`, `npm run build` and `make design-check` pass with the model stopped.
