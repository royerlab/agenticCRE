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
# Optimization objective: 0.7 × sigmoid(log_gap) + 0.3 × sigmoid(target_mean − 1.0)
#   - log_gap = specificity = log(T+ε) − log(B_mean+ε)  [main objective]
#   - target_mean = absolute expression in target cell type [secondary]
#
# Selection: darwinian — sigmoid-scaled scoring + novelty bonus to prevent
#   winner-take-all (one strategy dominating all rounds). Better than top-k for
#   a single-score objective. Pareto (true multi-objective) needs 2 eval scripts
#   — deferred to Phase 2.
#
# --reflection: LLM analyzes failures between rounds to guide next round
# --materializer file: strategy JSON written to temp file, path passed to eval script
# -p 1: one eval at a time (avoid SLURM / GPU queue pile-up)
# --eval-timeout: 7200s (2h) — ISM on GPU can take up to 30 min per strategy

fanout run "$(cat "$TASK_FILE")" \
    -m "$MODEL" \
    -n "$N_AGENTS" \
    -s darwinian \
    --k 2 \
    -r "$ROUNDS" \
    --eval-script "${SCRIPT_DIR}/eval_strategy.sh" \
    --materializer file \
    --file-ext .json \
    --solution-format raw \
    --reflection \
    -p 1 \
    --eval-timeout 7200 \
    -v
