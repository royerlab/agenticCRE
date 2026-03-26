#!/bin/bash
# ---------------------------------------------------------------------------
# Pareto Sweep — Preemptible Version
#
# Same 20 seeds × 4 objectives grid as 08_submit_pareto_sweep.sh but:
#   - Uses the 'preempted' partition (lower priority, can be preempted)
#   - Shorter time limit (45 min) — enough for ~30-40 ISM rounds
#   - --resume flag: picks up from existing CSV if preempted
#   - Resubmit this script multiple times until all 80 tasks reach 100 rounds
#
# Usage:
#   # Submit (or resubmit after preemption)
#   bash scripts/seed_exploration/10_submit_pareto_preempt.sh
#
#   # For a different cell type
#   bash scripts/seed_exploration/10_submit_pareto_preempt.sh "adaxial cell"
#
#   # Dry run
#   bash scripts/seed_exploration/10_submit_pareto_preempt.sh --dry-run
#
#   # Check which tasks still need work
#   bash scripts/seed_exploration/10_submit_pareto_preempt.sh --status
# ---------------------------------------------------------------------------

#SBATCH --time=00:45:00
#SBATCH --partition=preempted
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=100G
#SBATCH --gres=gpu:1
#SBATCH --requeue
#SBATCH --signal=B:USR1@120

set -euo pipefail

# ============================================================================
# CONFIGURATION (same grid as 08_submit_pareto_sweep.sh)
# ============================================================================

SEEDS=(0 1 7 13 37 42 73 77 108 123 256 314 333 444 512 666 777 888 999 2024)
NUM_SEEDS=${#SEEDS[@]}

OBJECTIVES=(
    "simple|simple|0.1"
    "log_gap_eps01|log_gap|0.1"
    "log_gap_eps001|log_gap|0.01"
    "target_only|target_only|0.1"
)
NUM_OBJECTIVES=${#OBJECTIVES[@]}

TOTAL_JOBS=$((NUM_SEEDS * NUM_OBJECTIVES))
ARRAY_MAX=$((TOTAL_JOBS - 1))

ROUNDS=100
PATIENCE=50
MIN_IMPROVEMENT=0.001
TIMEPOINT="16hpf"

# ============================================================================
# ARGUMENT PARSING
# ============================================================================

DRY_RUN=false
STATUS_ONLY=false
TARGET="midbrain hindbrain boundary"

for arg in "$@"; do
    case "$arg" in
        --dry-run) DRY_RUN=true ;;
        --status) STATUS_ONLY=true ;;
        *) TARGET="$arg" ;;
    esac
done

CELLTYPE_CLEAN=$(echo "$TARGET" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9]/_/g' | sed 's/__*/_/g' | sed 's/^_//;s/_$//')
DIR_NAME="pareto-sweep-${CELLTYPE_CLEAN}"

# ============================================================================
# PATHS
# ============================================================================

REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration"
if [ ! -d "$REPO_ROOT" ]; then
    REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
fi

EVOLVE_SCRIPT="${REPO_ROOT}/scripts/seed_exploration/02_evolve_with_start_sequence.py"
MODEL_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
DATA_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/data/celltypes_chrom_split_v1"
BASE_OUTPUT="${REPO_ROOT}/results/${DIR_NAME}"

# ============================================================================
# TASK MAPPING
# ============================================================================

decode_task() {
    local task_id=$1
    local obj_idx=$((task_id / NUM_SEEDS))
    local seed_idx=$((task_id % NUM_SEEDS))
    SEED=${SEEDS[$seed_idx]}
    IFS='|' read -r OBJ_NAME OBJ_FLAG OBJ_EPSILON <<< "${OBJECTIVES[$obj_idx]}"
}

# ============================================================================
# STATUS CHECK: Find incomplete tasks
# ============================================================================

find_incomplete_tasks() {
    local incomplete=""
    local n_done=0
    local n_incomplete=0

    for task_id in $(seq 0 $ARRAY_MAX); do
        decode_task $task_id
        local csv_dir="${BASE_OUTPUT}/${OBJ_NAME}/seed_${SEED}"
        local csv_file=$(ls "${csv_dir}"/evolved_promoter_*_single.csv 2>/dev/null | head -1)

        if [ -z "$csv_file" ] || [ ! -f "$csv_file" ]; then
            incomplete="${incomplete:+$incomplete,}$task_id"
            n_incomplete=$((n_incomplete + 1))
        else
            local n_rounds=$(python3 -c "
import pandas as pd
try:
    df = pd.read_csv('$csv_file')
    print(int(df['Round'].iloc[-1]) if len(df) > 0 else 0)
except: print(0)
" 2>/dev/null)
            n_rounds=${n_rounds:-0}
            if [ "$n_rounds" -lt "$ROUNDS" ]; then
                incomplete="${incomplete:+$incomplete,}$task_id"
                n_incomplete=$((n_incomplete + 1))
                if [ "$STATUS_ONLY" = true ]; then
                    echo "  Task $task_id: ${OBJ_NAME}/seed_${SEED} — ${n_rounds}/${ROUNDS} rounds"
                fi
            else
                n_done=$((n_done + 1))
            fi
        fi
    done

    echo ""
    echo "Progress: ${n_done}/${TOTAL_JOBS} complete, ${n_incomplete} remaining"
    INCOMPLETE_TASKS="$incomplete"
}

if [ "$STATUS_ONLY" = true ]; then
    echo "========================================"
    echo "PARETO SWEEP STATUS: ${TARGET}"
    echo "========================================"
    find_incomplete_tasks
    if [ -n "$INCOMPLETE_TASKS" ]; then
        echo ""
        echo "To resubmit incomplete: bash $0 \"${TARGET}\""
    else
        echo "All tasks complete!"
    fi
    exit 0
fi

# ============================================================================
# DRY RUN
# ============================================================================

if [ "$DRY_RUN" = true ]; then
    echo "========================================"
    echo "PARETO SWEEP (preemptible): ${TARGET} — DRY RUN"
    echo "========================================"
    find_incomplete_tasks
    echo ""
    if [ -n "$INCOMPLETE_TASKS" ]; then
        echo "Would submit array: ${INCOMPLETE_TASKS}"
    else
        echo "Nothing to submit — all tasks complete!"
    fi
    exit 0
fi

# ============================================================================
# SUBMISSION
# ============================================================================

if [ -z "${SLURM_ARRAY_TASK_ID:-}" ]; then
    echo "========================================"
    echo "PARETO SWEEP (preemptible): ${TARGET}"
    echo "========================================"

    find_incomplete_tasks

    if [ -z "$INCOMPLETE_TASKS" ]; then
        echo "All ${TOTAL_JOBS} tasks complete! Nothing to submit."
        exit 0
    fi

    mkdir -p "${BASE_OUTPUT}/logs"

    echo "Submitting to 'preempted' partition (array: ${INCOMPLETE_TASKS})..."
    exec sbatch \
        --job-name="pareto_p_${CELLTYPE_CLEAN}" \
        --output="${BASE_OUTPUT}/logs/pareto_p_%A_%a.out" \
        --error="${BASE_OUTPUT}/logs/pareto_p_%A_%a.err" \
        --array="${INCOMPLETE_TASKS}" \
        "$0" "$@"
fi

# ============================================================================
# INSIDE SLURM ARRAY TASK
# ============================================================================

# Handle preemption signal: flush CSV and exit cleanly
cleanup() {
    echo "Received preemption signal — exiting cleanly at $(date)"
    echo "Progress saved in CSV — resubmit to resume."
    exit 0
}
trap cleanup USR1

# --- Environment setup ---
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR" || true
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

# Pre-cleanup (non-fatal for NFS locks)
rm -rf ~/.local/share/genomepy || true
rm -rf ~/.cache/genomepy || true

module load anaconda
module load data.science
conda activate gReLu

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

# --- Decode task ---
TASK_ID=${SLURM_ARRAY_TASK_ID}
decode_task $TASK_ID

CONDITION="${OBJ_NAME}/seed_${SEED}"
OUTPUT_DIR="${BASE_OUTPUT}/${CONDITION}"
mkdir -p "$OUTPUT_DIR"

echo "========================================"
echo "PARETO SWEEP (preemptible): ${TARGET}"
echo "Task ID: $TASK_ID | Objective: ${OBJ_NAME} | Seed: ${SEED}"
echo "Partition: ${SLURM_JOB_PARTITION} | Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Start: $(date) | Resume: yes"
echo "========================================"

python "$EVOLVE_SCRIPT" \
    --device 0 \
    --model_dir "$MODEL_DIR" \
    --data_dir "$DATA_DIR" \
    --output_dir "$OUTPUT_DIR" \
    --target_celltype "$TARGET" \
    --timepoint "$TIMEPOINT" \
    --seed "$SEED" \
    --condition_name "${OBJ_NAME}_seed${SEED}" \
    --rounds "$ROUNDS" \
    --sequence_length 200 \
    --early_stopping_patience "$PATIENCE" \
    --min_improvement "$MIN_IMPROVEMENT" \
    --objective "$OBJ_FLAG" \
    --ratio_epsilon "$OBJ_EPSILON" \
    --resume

EXIT_CODE=$?

echo ""
echo "========================================"
echo "Done at: $(date) | Exit: $EXIT_CODE"
echo "========================================"

exit $EXIT_CODE
