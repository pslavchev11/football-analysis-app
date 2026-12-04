# REA × Claude Code — workflow kit

A drop-in setup for using [REA (Reverse Engineer Anything)](https://github.com/morluto/rea)
inside Claude Code projects: a subagent, slash commands, permission presets,
templates, and two tested helper scripts.

> Tested against `rea-agents@7.0.0` (Node 22.23.5, Linux) on a sample Electron app.

---

## 1. What REA gives Claude Code

REA is a local MCP server + CLI that lets Claude inspect **shipped** software without
source: native binaries (via Hopper / Ghidra / IDA / Kuna), Electron/JS apps and ASARs,
.NET assemblies, APKs, firmware, website bundles, HAR/pcap captures and runtime
behavior. Each result is **Evidence** (IDs, coverage, limitations, unknowns), so
Claude can separate what it *observed* from what it *inferred*.

Good fits for a full-stack team:

| Situation | REA route |
|-----------|-----------|
| "How does app X implement feature Y?" (Electron/desktop) | `analyze_javascript_application` → `trace_application_feature` |
| Our release leaks source maps / debug files / secrets? | `audit_release_exposure` (CI gate in this kit) |
| What changed between v1.8 and v1.9 of a dependency / our app? | `compare_application_versions` / `compare-artifacts` |
| Does our shipped bundle match our source? | `compare_source_to_bundle` |
| Which APIs does a SPA call (our staging app, or an authorized target)? | `analyze_web_bundle`, `capture_browser_scenario`, `inspect_web_network_capture` |
| Crash inside a closed native lib we depend on | `open_binary` + `analyze_function`, `inspect_recorded_crash` / `inspect_apple_ips` |
| What's inside this .NET / NuGet / VSIX / Docker OCI layout? | `inspect_managed_artifact`, `inspect_nuget_nupkg`, `inspect_vsix_package`, `inspect_oci_image_layout` |

Skip REA for code you have the source for — normal repo tools are cheaper.

---

## 2. Install REA for Claude Code (pick one)

Prereq: Node.js **22.23.4+**, **24.22.1+** or **26.12.1+**. Run setup from a directory
*outside* the project you'll analyze.

**A. Setup wizard (all projects)** — registers `mcpServers.rea` in `~/.claude.json`
and installs the `reverse-engineer-anything` skill in `~/.claude/skills`:

```bash
npx rea-agents setup            # choose Claude Code, approve the plan
# restart Claude Code
```

**B. Plugin (all projects)** — inside Claude Code:

```text
/plugin marketplace add morluto/rea
/plugin install rea@rea
```

Use A *or* B, not both (you'd get two `rea` servers). With the plugin,
`rea doctor` reports "missing" — ignore it and check `/mcp` instead.

**C. One project only** — install the CLI, then register at local scope from the project dir:

```bash
npm install --global rea-agents
claude mcp add --scope local rea -- "$(which node)" "$(npm root -g)/rea-agents/scripts/rea.mjs" mcp
```

REA's docs advise **against** `--scope project` (it writes `.mcp.json` into the repo).
Local scope does not install the skill — this kit's subagent covers that.

**Native analysis engine (optional):** Hopper (setup can install it with approval),
or your own Ghidra / IDA / Kuna. Static JS and .NET analysis need no engine.

**Verify:**

```bash
claude mcp list                 # shows rea
rea doctor --client claude_code --skill --json   # for options A / C
```

In Claude Code: `/mcp` → `rea` connected. Ask *"call binary_session with {} and list
what's available"* to see which tools and providers work on this machine.

**Update:** `rea update` (global install) or `npx rea-agents@latest setup`, then restart.

---

## 3. Install this kit into a project

```bash
cp -r rea-claude-kit/.claude rea-claude-kit/scripts rea-claude-kit/docs  your-project/
cp rea-claude-kit/.github/workflows/rea-release-gate.yml your-project/.github/workflows/   # optional
cat rea-claude-kit/CLAUDE.md.snippet >> your-project/CLAUDE.md
echo ".rea/" >> your-project/.gitignore
```

If your project already has `.claude/settings.json`, merge the `permissions.allow` list
instead of overwriting. The allow-list pre-approves **static** REA tools only; anything
that launches, attaches to or instruments a process still asks first.

What you get:

```
.claude/
  agents/rea-analyst.md        subagent: runs REA, keeps Evidence out of main context
  commands/rea-investigate.md  /rea-investigate <path> -- <question>
  commands/rea-spec.md         /rea-spec <slug>
  commands/rea-build.md        /rea-build <slug>
  commands/rea-compare.md      /rea-compare <old> <new> [-- focus]
  commands/rea-audit.md        /rea-audit <build path>
  settings.json                permission allow-list
docs/re/_templates/            findings-ledger.md, feature-spec.md
scripts/rea-trace-js.sh        CLI: analyze + trace a seed through a JS/Electron app
scripts/rea-release-gate.sh    CLI: fail the build on release exposure
.github/workflows/rea-release-gate.yml
CLAUDE.md.snippet
```

---

## 4. The workflow

```
 ┌──────────────┐   ┌─────────────────┐   ┌──────────────┐   ┌──────────────┐   ┌─────────────┐
 │ 0. Scope     │──▶│ 1. Investigate  │──▶│ 2. Spec      │──▶│ 3. Build     │──▶│ 4. Verify    │
 │ target+auth  │   │ rea-analyst     │   │ /rea-spec    │   │ /rea-build   │   │ tests, audit │
 └──────────────┘   │ /rea-investigate│   │ behavior→our │   │ spec only,   │   │ /rea-audit,  │
                    │ findings.md     │   │ architecture │   │ tests first  │   │ CI gate      │
                    └─────────────────┘   └──────────────┘   └──────────────┘   └─────────────┘
                     Evidence → .rea/     docs/re/<slug>/      our code          release
```

**0. Scope.** Name the exact artifact path and confirm you're allowed to analyze it
(your product, a dependency you license, an authorized security engagement,
interoperability). Write it in the ledger header.

**1. Investigate** — `/rea-investigate /abs/path/App.app -- how does offline search rank results?`
The `rea-analyst` subagent routes by target type, works summary-first, traces from a
seed, labels every claim observed/inferred/unknown with Evidence IDs, writes
`docs/re/<slug>/findings.md`, exports Evidence to `.rea/<slug>/`, and returns ≤40 lines.

**2. Spec** — `/rea-spec offline-search`
Converts findings into *our* requirements and design (frontend, API, DB), flags
requirements resting on inferred/unknown findings, and writes a test plan.

**3. Build** — `/rea-build offline-search`
Implements from `spec.md` only — it is told not to read findings or Evidence. Tests first.

**4. Verify** — run the suite; `/rea-audit` on desktop/web builds; CI gate on every PR.

### Why a subagent?

REA Evidence is big. In testing, a **4-file** Electron app produced **416 KB**
(~139k tokens) of complete Evidence, and one feature trace was 138 KB. Running REA in a
subagent keeps that out of your main coding context; you get back the ledger only.

### Strict clean-room mode (optional)

If you're reimplementing a third-party feature and want a hard boundary, use two Claude
Code profiles — REA's docs describe this pattern:

```bash
# Analyst profile: has REA
CLAUDE_CONFIG_DIR=~/.claude-rea npx rea-agents setup --client claude_code
CLAUDE_CONFIG_DIR=~/.claude-rea claude        # run /rea-investigate and /rea-spec here

# Builder profile: default, no REA registered
claude                                         # run /rea-build here, sees only spec.md
```

Profiles only control which session *sees* REA. For real isolation (the builder can't
read `.rea/` or run `npx rea-agents`), use a separate OS account or container.

---

## 5. Examples

### Example 1 — Learn how an Electron app wires a feature (tested)

Sample app: `main.js` registers `ipcMain.handle('notes:search', …)`, `preload.js` exposes
`window.api.search` via `contextBridge`, `search.js` does the work.

In Claude Code:

```text
/rea-investigate /Users/me/targets/demo-notes -- trace how search goes from the renderer to the search implementation
```

Or from the terminal with the kit script:

```bash
./scripts/rea-trace-js.sh /tmp/demoapp "notes:search"
```

Actual output (abridged):

```json
{
  "seed": "notes:search",
  "seed_matches": { "ipc-channel": 1, "ipc-handler": 1, "javascript-expression": 3 },
  "nodes_by_kind": { "browser-window": 1, "electron-preload": 1, "context-bridge-api": 1,
                     "ipc-channel": 2, "ipc-handler": 2, "javascript-module": 10, ... },
  "files": ["main.js", "preload.js", "search.js"],
  "limitations": ["A trace reports graph relationships, not proof that code executed ..."]
}
```

The app-level summary also reported 1 BrowserWindow, 1 preload, 1 contextBridge API with
2 members, and 2 literal IPC channels with 2 main-process handlers. Good seeds:
IPC channel names, UI strings, endpoint paths, localStorage keys, function names.

### Example 2 — Block releases that leak source (tested)

```bash
./scripts/rea-release-gate.sh "$PWD/dist" high
```

With a shipped `search.js.map` containing `sourcesContent`:

```
exposed        high    javascript.source_map_sources
not_observed   -       javascript.source_maps
unknown        -       electron.run_as_node
unknown        -       electron.asar_integrity
...
✗ Release exposure at or above 'high':
  - javascript.source_map_sources [high]: Ship the release without sourcesContent. ...
```

Exit 1 → CI fails. After removing the map: `✓ No exposure …`, exit 0.
Note: `rea audit-release-exposure` itself exits 0 even when it finds exposure — the
script turns findings into a failing status. In Claude Code, `/rea-audit dist/` also
finds the build config responsible (e.g. Vite `build.sourcemap`, webpack `devtool`).

### Example 3 — Re-implement a desktop feature in a web stack

```text
/rea-investigate "/Applications/SomeEditor.app" -- how does the clipboard bridge preserve rich text between the editor and other apps?
/rea-spec clipboard-bridge
/rea-build clipboard-bridge
```

Typical spec result for a React + Node stack: a `ClipboardService` with
`text/html` + `text/plain` + custom MIME fallback, an Async Clipboard API path in the
browser, a sanitization step on paste, and acceptance tests for each MIME combination —
written from the observed contract, not from copied code.

### Example 4 — What changed between two releases?

```text
/rea-compare /builds/app-1.8.0/resources/app.asar /builds/app-1.9.0/resources/app.asar -- auto-update
```

Returns added/removed IPC channels, endpoints, config keys and Electron settings with
Evidence IDs — useful for reviewing a vendor update, or confirming your own release
contains exactly what the changelog says.

### Example 5 — Debug a crash in a closed native dependency

```text
Use rea-analyst: open /usr/local/lib/libvendor.so, find the function in this
crash stack (offset 0x4a3f0), and explain what input would make it dereference null.
```

Needs a native engine (Ghidra/Hopper/IDA/Kuna). The analyst uses `open_binary`, then
`analyze_function` / `procedure_pseudo_code` / `find_xrefs_to_name`. For Apple crash
logs use `inspect_apple_ips`; for Linux cores `inspect_recorded_crash`.

### Example 6 — Map the API surface of a SPA (your staging app)

REA doesn't fetch a URL itself. It attaches to a Chrome you start with a debugging port:

```bash
google-chrome --remote-debugging-port=9222 --user-data-dir=/tmp/rea-browser-profile https://staging.myapp.dev
```

```text
Use rea-analyst: attach to the browser on 127.0.0.1:9222, select the staging.myapp.dev
tab, list every API origin and endpoint its scripts reference, then compare with the
HAR at ./captures/session.har.
```

Uses `list_browser_targets` → `inspect_web_page` → `analyze_web_bundle` → `inspect_web_network_capture` →
`compare-static-and-observed-endpoints`. SPAs often call APIs on *another* origin: when
capturing live traffic, pass the page origin **and** the API origins in `allowed_origins`
(the default scope is the page origin only), and check `completeness.excluded` before
concluding an API isn't used.

---

## 6. Gotchas found while testing

- **Summary first.** Complete Evidence is huge even for tiny apps; always page it.
- **CLI output shape.** Over budget, `analyze-javascript-application --json` returns
  `{summary, evidence_bundle, delivery}`; the full bundle is at
  `delivery.next.arguments.source.path` and the application record is `.records[0]`.
  Pass that record (not the wrapper) to `trace-application-feature`, or you get
  `evidence_integrity_mismatch`. `rea-trace-js.sh` handles this.
- **Run `npx` outside the target project** (the scripts `cd` to `$TMPDIR`) so a
  project-local package can't shadow REA.
- **Absolute paths** for targets, especially over MCP.
- **Retained Evidence IDs are per MCP connection.** Export a bundle
  (`export_evidence_bundle`) before closing if you want to continue later.
- **Static ≠ runtime.** A trace shows relationships, not execution. Runtime tools
  (process capture, Frida, browser scenarios) actually run things — keep them behind
  a permission prompt (this kit's allow-list does).
- **Hopper on macOS:** complete its first-run demo/license dialog once before unattended use.

---

## 7. Responsible use

Use REA on software you own or are authorized to examine. REA's own disclaimer rules
out circumventing DRM/license checks/anti-cheat, bypassing auth, and copying
proprietary code or assets. Reverse-engineering rights also depend on your
jurisdiction and the target's license, so check with legal for third-party targets.
This kit's workflow writes specs in your own words and builds from them,
not from decompiled code.
