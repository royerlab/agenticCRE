#!/bin/bash
# ---------------------------------------------------------------------------
# Pareto Sweep — Multi-Seed x Multi-Objective SLURM Array Job
#
# Explores the Pareto landscape by running ISM with different seeds AND
# different objective functions. Each combination produces a trajectory
# landing at a different point in (Target Expression, Specificity) space.
#
# Grid:
#   Seeds (20):      0, 1, 7, 13, 37, 42, 73, 77, 108, 123,
#                    256, 314, 333, 444, 512, 666, 777, 888, 999, 2024
#   Objectives (4):  simple (T-B), log_gap ε=0.1, log_gap ε=0.01, target_only
#   Total:           20 x 4 = 80 array tasks
#
# Usage:
#   # Submit for MHB (default)
#   bash scripts/seed_exploration/08_submit_pareto_sweep.sh
#
#   # Submit for a different cell type
#   bash scripts/seed_exploration/08_submit_pareto_sweep.sh "adaxial cell"
#
#   # Dry run (print task mapping without submitting)
#   bash scripts/seed_exploration/08_submit_pareto_sweep.sh --dry-run
#
# Output:
#   results/pareto-sweep-<celltype>/
#   ├── simple/seed_0/          evolved_promoter_*.csv
#   ├── simple/seed_1/          ...
#   ├── log_gap_eps01/seed_0/   ...
#   ├── log_gap_eps001/seed_0/  ...
#   ├── target_only/seed_0/     ...
#   └── logs/                   SLURM stdout/stderr
# ---------------------------------------------------------------------------

#SBATCH --time=02:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=100G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"

set -euo pipefail

# ============================================================================
# CONFIGURATION — Edit these to change the sweep
# ============================================================================

SEEDS=(0 1 7 13 37 42 73 77 108 123 256 314 333 444 512 666 777 888 999 2024)
NUM_SEEDS=${#SEEDS[@]}

# Objectives: name, --objective flag, --ratio_epsilon
# Format: "display_name|objective_flag|epsilon"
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
TARGET="midbrain hindbrain boundary"

for arg in "$@"; do
    if [ "$arg" = "--dry-run" ]; then
        DRY_RUN=true
    else
        TARGET="$arg"
    fi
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
# TASK MAPPING: SLURM_ARRAY_TASK_ID → (seed, objective)
#
# Layout: task 0..19 = objective 0 (simple), seeds 0..19
#         task 20..39 = objective 1 (log_gap_eps01), seeds 0..19
#         etc.
# ============================================================================

decode_task() {
    local task_id=$1
    local obj_idx=$((task_id / NUM_SEEDS))
    local seed_idx=$((task_id % NUM_SEEDS))

    SEED=${SEEDS[$seed_idx]}

    IFS='|' read -r OBJ_NAME OBJ_FLAG OBJ_EPSILON <<< "${OBJECTIVES[$obj_idx]}"
}

# ============================================================================
# DRY RUN: Print task mapping
# ============================================================================

if [ "$DRY_RUN" = true ]; then
    echo "========================================"
    echo "PARETO SWEEP: ${TARGET} (DRY RUN)"
    echo "========================================"
    echo "  Seeds (${NUM_SEEDS}): ${SEEDS[*]}"
    echo "  Objectives (${NUM_OBJECTIVES}):"
    for obj in "${OBJECTIVES[@]}"; do
        IFS='|' read -r name flag eps <<< "$obj"
        echo "    - ${name} (--objective ${flag} --ratio_epsilon ${eps})"
    done
    echo "  Total jobs: ${TOTAL_JOBS} (array 0-${ARRAY_MAX})"
    echo "  Output: ${BASE_OUTPUT}/"
    echo ""
    echo "Task mapping (first and last 5):"
    echo "  ID  | Objective        | Seed"
    echo "  ----|------------------|------"
    for task_id in 0 1 2 3 4 $((TOTAL_JOBS-5)) $((TOTAL_JOBS-4)) $((TOTAL_JOBS-3)) $((TOTAL_JOBS-2)) $((TOTAL_JOBS-1)); do
        decode_task $task_id
        printf "  %-3d | %-16s | %d\n" "$task_id" "$OBJ_NAME" "$SEED"
    done
    echo ""
    echo "Estimated GPU hours: ~${TOTAL_JOBS} hrs (${TOTAL_JOBS} tasks x ~1 hr each)"
    echo "To submit: bash $0 \"${TARGET}\""
    exit 0
fi

# ============================================================================
# SUBMISSION (if not inside SLURM array yet)
# ============================================================================

if [ -z "${SLURM_ARRAY_TASK_ID:-}" ]; then
    echo "========================================"
    echo "PARETO SWEEP: ${TARGET}"
    echo "========================================"
    echo "  Seeds: ${NUM_SEEDS}"
    echo "  Objectives: ${NUM_OBJECTIVES}"
    echo "  Total jobs: ${TOTAL_JOBS}"
    echo "  Output: ${BASE_OUTPUT}/"
    echo ""

    mkdir -p "${BASE_OUTPUT}/logs"

    echo "Submitting SLURM array job (0-${ARRAY_MAX})..."
    exec sbatch \
        --job-name="pareto_${CELLTYPE_CLEAN}" \
        --output="${BASE_OUTPUT}/logs/pareto_%A_%a.out" \
        --error="${BASE_OUTPUT}/logs/pareto_%A_%a.err" \
        --array="0-${ARRAY_MAX}" \
        "$0" "$@"
fi

# ============================================================================
# INSIDE SLURM ARRAY TASK
# ============================================================================

# --- Environment setup ---
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

# Pre-cleanup to avoid corruption (non-fatal — NFS locks from concurrent tasks)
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
echo "PARETO SWEEP: ${TARGET}"
echo "Array Task ID: $TASK_ID"
echo "Objective: ${OBJ_NAME} (--objective ${OBJ_FLAG} --ratio_epsilon ${OBJ_EPSILON})"
echo "Seed: ${SEED}"
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Start time: $(date)"
echo "Output: ${OUTPUT_DIR}"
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
    --ratio_epsilon "$OBJ_EPSILON"

EXIT_CODE=$?

echo ""
echo "========================================"
echo "Job complete at: $(date)"
echo "Exit code: $EXIT_CODE"
echo "Condition: ${OBJ_NAME} / seed=${SEED}"
echo "Output: $OUTPUT_DIR"
echo "========================================"

exit $EXIT_CODE
