#!/usr/bin/env bash
# Fail a build when REA finds exposure in YOUR OWN shipped artifact
# (source maps with sourcesContent, debug companions, credential markers,
# risky Electron fuses, ...).
#
# Usage: scripts/rea-release-gate.sh /absolute/path/to/dist-or-.app-or.asar [min-severity]
#   min-severity: high (default) | medium | low | info
set -euo pipefail

TARGET="${1:?usage: rea-release-gate.sh /abs/path/to/build [high|medium|low|info]}"
MIN="${2:-high}"
OUT="${REA_OUT:-.rea/release-gate}"
mkdir -p "$OUT"

if command -v rea >/dev/null 2>&1; then REA=(rea); else REA=(npx -y rea-agents@latest); fi
(cd "${TMPDIR:-/tmp}" && "${REA[@]}" audit-release-exposure "$TARGET" --json 2>/dev/null) >"$OUT/audit.json"

jq -r '.normalized_result.checks[] | "\(.status)\t\(.severity // "-")\t\(.id)"' "$OUT/audit.json" \
  | while IFS=$'\t' read -r s sev id; do printf '%-14s %-7s %s\n' "$s" "$sev" "$id"; done

FAILS="$(jq --arg min "$MIN" '
  ({"high":3,"medium":2,"low":1,"info":0}) as $rank
  | [.normalized_result.checks[]
     | select(.status == "exposed" and ($rank[.severity // "info"] >= $rank[$min]))]' "$OUT/audit.json")"

if [[ "$(jq length <<<"$FAILS")" -gt 0 ]]; then
  echo; echo "✗ Release exposure at or above '$MIN':"
  jq -r '.[] | "  - \(.id) [\(.severity)]: \(.remediation)"' <<<"$FAILS"
  exit 1
fi
echo; echo "✓ No exposure at or above '$MIN' (unknown / not_assessed checks are listed above — review them)."
