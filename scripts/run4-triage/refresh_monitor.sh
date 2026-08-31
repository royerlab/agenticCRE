#!/usr/bin/env bash
# Regenerate the Run4 fleet console from observed state. Safe to run any time.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
WF="${RUN4_WORKFLOWS_DIR:?set RUN4_WORKFLOWS_DIR to the session subagents/workflows dir}"
OUT="$REPO/results/run4-triage"
mkdir -p "$OUT"
python3.12 "$HERE/collect_state.py"  "$WF" "$REPO" "$OUT/state.json"
python3.12 "$HERE/render_monitor.py" "$OUT/state.json" "$OUT/fleet-console.html"
