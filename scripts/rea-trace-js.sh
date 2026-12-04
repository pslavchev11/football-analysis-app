#!/usr/bin/env bash
# Trace one feature seed (an IPC channel, string, endpoint, etc.) through a
# JavaScript / Electron app with the REA CLI, and print a compact summary.
#
# Usage: scripts/rea-trace-js.sh /absolute/path/to/app-or.asar "seed string" [out-dir]
#
# Full Evidence is written to OUT_DIR (default .rea/<slug>) so Claude can page it
# later instead of loading hundreds of KB into context.
set -euo pipefail

APP="${1:?usage: rea-trace-js.sh /abs/path/to/app \"seed\" [out-dir]}"
SEED="${2:?usage: rea-trace-js.sh /abs/path/to/app \"seed\" [out-dir]}"
SLUG="$(printf '%s' "$SEED" | tr -c 'A-Za-z0-9' '-' | sed 's/-\+/-/g; s/^-//; s/-$//')"
OUT="${3:-.rea/${SLUG:-trace}}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"

# Prefer a global `rea`; otherwise use npx from a neutral directory so a
# project-local package can't shadow it.
if command -v rea >/dev/null 2>&1; then REA=(rea); else REA=(npx -y rea-agents@latest); fi
run_rea() { (cd "${TMPDIR:-/tmp}" && "${REA[@]}" "$@"); }

echo "▸ Analyzing $APP" >&2
run_rea analyze-javascript-application "$APP" --json 2>"$OUT/analyze.log" >"$OUT/analysis.json"

# Large results are delivered as a summary + a cached bundle file; small ones inline.
BUNDLE="$(jq -r '.delivery.next.arguments.source.path // empty' "$OUT/analysis.json")"
if [[ -n "$BUNDLE" ]]; then
  jq '.records[0]' "$BUNDLE" >"$OUT/application.json"
else
  cp "$OUT/analysis.json" "$OUT/application.json"
fi

jq -n --slurpfile app "$OUT/application.json" --arg seed "$SEED" \
  '{application: $app[0], seed: {kind: "string", value: $seed}, direction: "both"}' >"$OUT/trace-input.json"

echo "▸ Tracing seed: $SEED" >&2
run_rea trace-application-feature "$OUT/trace-input.json" --json 2>"$OUT/trace.log" >"$OUT/trace.json"

if jq -e '.error' "$OUT/trace.json" >/dev/null 2>&1; then
  jq '{error, code, message}' "$OUT/trace.json"; exit 1
fi

# Compact, agent-friendly summary
jq '{
  evidence_id,
  seed: .normalized_result.seed.value,
  seed_matches: [.normalized_result.seed_matches[] | .kind] | group_by(.) | map({(.[0]): length}) | add,
  nodes_by_kind: [.normalized_result.graph.nodes[] | .kind] | group_by(.) | map({(.[0]): length}) | add,
  files: [.normalized_result.graph.nodes[].observations[]?.evidence.location.value.source // empty] | unique,
  limitations: (.normalized_result.limitations // [] | .[:3])
}' "$OUT/trace.json" | tee "$OUT/trace-summary.json"

echo "▸ Full evidence: $OUT" >&2
