#!/usr/bin/env bash
# eval_strategy.sh — fanout evaluator 1 of 2: SPECIFICITY score
#
# fanout passes two arguments:
#   $1  strategy config JSON file (materialised by fanout)
#   $2  workspace dir (shared with eval_expression.sh for the same solution)
#
# This script:
#   1. Runs ISM optimization using the strategy config
#   2. Saves trajectory CSV to $WORKSPACE/trajectory.csv (for eval_expression.sh)
#   3. Returns sigmoid(log_gap_final) — the SPECIFICITY score [0.0, 1.0]
#
# eval_expression.sh reads $WORKSPACE/trajectory.csv and returns the EXPRESSION score.
# Together they enable true Pareto selection across both objectives.
#
# Usage (by fanout):
#   eval_strategy.sh <strategy_config_file> <workspace_dir>
#
# Returns: single float on stdout (specificity score)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

CONFIG_FILE="${1:?Usage: eval_strategy.sh <config_file> [workspace_dir]}"
# $2 = fanout workspace dir (shared with eval_expression.sh for same solution)
WORKSPACE_DIR="${2:-}"

# ── Output directory: unique per eval run ─────────────────────────────────────
TIMESTAMP="$(date +%Y%m%d_%H%M%S)_$$"
OUTPUT_DIR="${REPO_ROOT}/results/auto-design/run_${TIMESTAMP}"
mkdir -p "$OUTPUT_DIR"

# Copy original LLM-proposed config for audit
cp "$CONFIG_FILE" "$OUTPUT_DIR/strategy_original.json"

# ── External seed assignment (enforces diversity across concurrent evals) ──────
# AUTODESIGN_SEED_COUNTER_DIR must point to the SLURM job's log dir (set by
# submit_fanout_eval.sh). Each eval atomically claims the next slot in
# ASSIGNED_SEEDS, overriding whatever seed the LLM proposed.
# Falls back gracefully (no override) if the env var is not set.
ASSIGNED_SEEDS=(7 42 73 108 256 314 512 999)
if [[ -n "${AUTODESIGN_SEED_COUNTER_DIR:-}" ]]; then
    COUNTER_FILE="${AUTODESIGN_SEED_COUNTER_DIR}/seed_counter.txt"
    LOCK_FILE="${AUTODESIGN_SEED_COUNTER_DIR}/seed_counter.lock"
    touch "$LOCK_FILE"

    # Atomically read-and-increment the counter
    COUNTER=$(
        flock -x "$LOCK_FILE" bash -c "
            val=\$(cat '$COUNTER_FILE' 2>/dev/null || echo 0)
            echo \$((val + 1)) > '$COUNTER_FILE'
            echo \$val
        "
    )
    SEED_IDX=$((COUNTER % ${#ASSIGNED_SEEDS[@]}))
    OVERRIDE_SEED="${ASSIGNED_SEEDS[$SEED_IDX]}"

    echo "[eval] Seed override: eval#${COUNTER} → slot ${SEED_IDX} → seed_value=${OVERRIDE_SEED}" >&2

    # Write seeded config (replaces LLM seed choice with the assigned one)
    python3 -c "
import json
c = json.load(open('${CONFIG_FILE}'))
c['seed_value'] = ${OVERRIDE_SEED}
print(json.dumps(c, indent=2))
" > "${OUTPUT_DIR}/strategy_seeded.json"
    CONFIG_FILE="${OUTPUT_DIR}/strategy_seeded.json"
fi

# Canonical audit copy (seeded if override applied, original otherwise)
cp "$CONFIG_FILE" "$OUTPUT_DIR/strategy.json"

# ── Detect execution environment ──────────────────────────────────────────────
DRY_RUN="${AUTODESIGN_DRY_RUN:-0}"
ON_GPU_NODE=0
if nvidia-smi &>/dev/null; then
    ON_GPU_NODE=1
fi

echo "[eval] Config: $CONFIG_FILE" >&2
echo "[eval] Output: $OUTPUT_DIR" >&2
echo "[eval] GPU node: $ON_GPU_NODE, dry_run: $DRY_RUN" >&2

# ── Run optimization ──────────────────────────────────────────────────────────
RUN_CMD="python ${SCRIPT_DIR}/run_strategy.py \
    --config $CONFIG_FILE \
    --output $OUTPUT_DIR \
    --celltype 'midbrain hindbrain boundary' \
    --timepoint 16hpf"

if [[ "$DRY_RUN" == "1" ]]; then
    RUN_CMD="$RUN_CMD --dry-run"
fi

if [[ "$ON_GPU_NODE" == "1" || "$DRY_RUN" == "1" ]]; then
    # Already on GPU (or dry run) — run directly
    eval "$RUN_CMD"
else
    # Submit to SLURM GPU queue and wait for completion
    JOB_SCRIPT=$(mktemp /tmp/autodesign_XXXXXX.sh)
    cat > "$JOB_SCRIPT" << SLURM
#!/usr/bin/env bash
#SBATCH --job-name=autodesign_eval
#SBATCH --partition=gpu
#SBATCH --gres=gpu:h200:1
#SBATCH --mem=64G
#SBATCH --cpus-per-task=4
#SBATCH --time=2:00:00
#SBATCH --output=${OUTPUT_DIR}/slurm_%j.log

module load anaconda
module load data.science
conda activate gReLu

cd ${REPO_ROOT}
$RUN_CMD
SLURM

    JOB_ID=$(sbatch --parsable "$JOB_SCRIPT")
    rm "$JOB_SCRIPT"
    echo "[eval] Submitted SLURM job $JOB_ID" >&2

    # Poll until done (max 2h)
    MAX_WAIT=7200
    ELAPSED=0
    while true; do
        STATUS=$(squeue -j "$JOB_ID" -h -o "%T" 2>/dev/null || echo "DONE")
        if [[ "$STATUS" == "DONE" || -z "$STATUS" ]]; then
            break
        fi
        echo "[eval] Job $JOB_ID status: $STATUS (${ELAPSED}s elapsed)" >&2
        sleep 30
        ELAPSED=$((ELAPSED + 30))
        if [[ $ELAPSED -ge $MAX_WAIT ]]; then
            echo "[eval] TIMEOUT waiting for job $JOB_ID" >&2
            echo "0.0"
            exit 0
        fi
    done
    echo "[eval] Job $JOB_ID complete" >&2
fi

# ── Score the result ──────────────────────────────────────────────────────────
TRAJECTORY="${OUTPUT_DIR}/trajectory.csv"
if [[ ! -f "$TRAJECTORY" ]]; then
    echo "[eval] ERROR: trajectory.csv not found at $TRAJECTORY" >&2
    echo "0.0"
    exit 0
fi

# Copy trajectory and seeded strategy to fanout workspace.
# eval_expression.sh reads trajectory.csv; report_run.py reads strategy.json
# to show the actual assigned seed (not the LLM's placeholder).
if [[ -n "$WORKSPACE_DIR" ]]; then
    cp "$TRAJECTORY" "${WORKSPACE_DIR}/trajectory.csv"
    cp "$OUTPUT_DIR/strategy.json" "${WORKSPACE_DIR}/strategy.json"
    echo "[eval] Trajectory + strategy copied to workspace: ${WORKSPACE_DIR}/" >&2
fi

# Return SPECIFICITY score: sigmoid(log_gap)
python "${SCRIPT_DIR}/score_trajectory.py" --metric specificity "$TRAJECTORY"
