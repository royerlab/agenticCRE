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
N_AGENTS=8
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
# TRUE PARETO optimization across two independent objectives:
#
#   Objective 1 (eval_strategy.sh):   sigmoid(log_gap)
#     log_gap = log(T+ε) − log(B_mean+ε)  →  SPECIFICITY
#     Favours strategies that cleanly distinguish MHB from all 24 other cell types.
#
#   Objective 2 (eval_expression.sh): sigmoid(target_mean − 1.0)
#     target_mean = absolute predicted expression  →  BRIGHTNESS
#     Favours strategies that produce high absolute signal for lightsheet imaging.
#
# The two objectives trade off: very high specificity often comes at lower absolute
# expression. Pareto selection preserves BOTH ends of the trade-off frontier instead
# of collapsing to a single weighted score.
#
# Selection: pareto — non-dominated front across (specificity, expression).
#   eval_strategy.sh runs ISM and writes trajectory.csv to the fanout workspace.
#   eval_expression.sh reads the same trajectory (no second GPU run needed).
#
# -p 1: sequential evals — one ISM job at a time, one GPU per eval.
#        GPU contention at -p 4 serializes anyway (4 jobs fight for one H200).
#        eval_strategy.sh runs ISM and writes trajectory.csv; eval_expression.sh reads it (no
#        second GPU run). Both evaluators share the same fanout workspace dir per solution.
# --eval-timeout: 7200s (2h) per evaluator call
# No --reflection: keeps agent strategies independent across rounds for better diversity.

fanout run "$(cat "$TASK_FILE")" \
    -m "$MODEL" \
    -n "$N_AGENTS" \
    -s pareto \
    --k 2 \
    -r "$ROUNDS" \
    --eval-script "${SCRIPT_DIR}/eval_strategy.sh" \
    --eval-script2 "${SCRIPT_DIR}/eval_expression.sh" \
    --materializer file \
    --file-ext .json \
    --solution-format raw \
    -p 1 \
    --eval-timeout 7200 \
    -v
