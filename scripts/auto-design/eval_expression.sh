#!/usr/bin/env bash
# eval_expression.sh — fanout evaluator 2 of 2: EXPRESSION (brightness) score
#
# fanout passes two arguments:
#   $1  strategy config JSON file (same as eval_strategy.sh received)
#   $2  workspace dir (shared with eval_strategy.sh for the same solution)
#
# eval_strategy.sh (which runs first) saves the ISM trajectory to:
#   $WORKSPACE_DIR/trajectory.csv
#
# This script reads that trajectory and returns sigmoid(target_mean - 1.0),
# the EXPRESSION score — no second ISM run needed.
#
# Together with eval_strategy.sh, this enables true Pareto selection:
#   fanout run ... --eval-script eval_strategy.sh \
#                  --eval-script2 eval_expression.sh \
#                  -s pareto
#
# Usage (by fanout):
#   eval_expression.sh <strategy_config_file> <workspace_dir>
#
# Returns: single float on stdout (expression score)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

CONFIG_FILE="${1:?Usage: eval_expression.sh <config_file> <workspace_dir>}"
WORKSPACE_DIR="${2:?eval_expression.sh requires workspace_dir as \$2}"

TRAJECTORY="${WORKSPACE_DIR}/trajectory.csv"

echo "[eval_expr] workspace: $WORKSPACE_DIR" >&2

# Wait briefly for eval_strategy.sh to finish writing the trajectory
# (fanout runs evaluators sequentially by default with -p 1)
MAX_WAIT=30
ELAPSED=0
while [[ ! -f "$TRAJECTORY" ]]; do
    if [[ $ELAPSED -ge $MAX_WAIT ]]; then
        echo "[eval_expr] ERROR: trajectory.csv not found after ${MAX_WAIT}s at $TRAJECTORY" >&2
        echo "0.0"
        exit 0
    fi
    sleep 2
    ELAPSED=$((ELAPSED + 2))
done

# Return EXPRESSION score: sigmoid(target_mean - 1.0)
/home/yang-joon.kim/.conda/envs/gReLu/bin/python \
    "${SCRIPT_DIR}/score_trajectory.py" --metric expression "$TRAJECTORY"
