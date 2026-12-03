---
description: Diff two shipped versions of an app (what actually changed)
argument-hint: <old path> <new path> [-- focus area]
---

Compare these two shipped builds with REA: $ARGUMENTS

Use the **rea-analyst** subagent:
- JS/Electron: `analyze_javascript_application` on each (`detail: "summary"`), then
  `compare_application_versions` with both retained Evidence IDs.
- Native/archives: `open_binary` + `inspect_artifact` on each, or `rea compare-artifacts`.
- If a focus area is given, trace it in both versions with `trace_application_feature`.

Return: added / removed / changed modules, IPC channels, endpoints, config keys and
Electron security settings, each with evidence IDs. Save to `docs/re/compare-<old>-<new>/findings.md`.
