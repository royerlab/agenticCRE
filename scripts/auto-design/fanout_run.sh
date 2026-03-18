#!/usr/bin/env bash
# fanout_run.sh — Launch a fanout run for AutoDesign
#
# Usage:
#   ./fanout_run.sh [--celltype mhb] [--rounds 4] [--agents 5] [--steps 30] [--dry-run]
#
# Requirements:
#   - fanout installed: pip install fanout  (or: cd /path/to/fanout && pip install -e .)
#   - OPENROUTER_API_KEY set (fanout uses OpenRouter for model access)
#   - OR: set ANTHROPIC_API_KEY if using direct Anthropic API

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Defaults ──────────────────────────────────────────────────────────────────
CELLTYPE="mhb"
ROUNDS=4
N_AGENTS=5
DRY_RUN=0

# API backend: anthropic | openai | openrouter (default)
# Set FANOUT_API_BACKEND in env to override.
# Model string format varies by backend:
#   anthropic  → "claude-sonnet-4-6"        (no prefix, uses ANTHROPIC_API_KEY)
#   openai     → "gpt-4o-mini"              (no prefix, uses OPENAI_API_KEY)
#   openrouter → "anthropic/claude-haiku-4" (with prefix, uses OPENROUTER_API_KEY)
BACKEND="${FANOUT_API_BACKEND:-anthropic}"
case "$BACKEND" in
    anthropic)  MODEL="claude-sonnet-4-6" ;;
    openai)     MODEL="gpt-4o-mini" ;;
    openrouter) MODEL="anthropic/claude-sonnet-4-6" ;;
    *)          echo "Unknown FANOUT_API_BACKEND: $BACKEND"; exit 1 ;;
esac
export FANOUT_API_BACKEND="$BACKEND"

# ── Parse args ────────────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
    case "$1" in
        --celltype) CELLTYPE="$2"; shift 2 ;;
        --rounds)   ROUNDS="$2";   shift 2 ;;
        --agents)   N_AGENTS="$2"; shift 2 ;;
        --dry-run)  DRY_RUN=1;     shift ;;
        *) echo "Unknown arg: $1"; exit 1 ;;
    esac
done

# ── Task prompt ───────────────────────────────────────────────────────────────
TASK_FILE="${SCRIPT_DIR}/task_${CELLTYPE}.txt"
if [[ ! -f "$TASK_FILE" ]]; then
    echo "ERROR: Task file not found: $TASK_FILE" >&2
    exit 1
fi

# ── Export dry-run flag for eval_strategy.sh ─────────────────────────────────
export AUTODESIGN_DRY_RUN="$DRY_RUN"

if [[ "$DRY_RUN" == "1" ]]; then
    echo "[fanout_run] DRY RUN mode — no real GPU jobs will run"
fi

echo "[fanout_run] celltype=$CELLTYPE rounds=$ROUNDS agents=$N_AGENTS model=$MODEL"
echo "[fanout_run] Launching fanout..."

# ── Run fanout ────────────────────────────────────────────────────────────────
# -s pareto: preserve Pareto front across (specificity, expression) — two objectives
# --reflection: LLM analyzes failures between rounds to guide next round
# --materializer file: strategy JSON written to temp file, path passed to eval script
# -p 1: one eval at a time (avoid SLURM queue pile-up)

fanout run "$(cat "$TASK_FILE")" \
    -m "$MODEL" \
    -n "$N_AGENTS" \
    -s pareto \
    -r "$ROUNDS" \
    --eval-script "${SCRIPT_DIR}/eval_strategy.sh" \
    --materializer file \
    --reflection \
    -p 1 \
    -v
