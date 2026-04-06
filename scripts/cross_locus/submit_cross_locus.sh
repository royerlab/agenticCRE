#!/bin/bash
# ---------------------------------------------------------------------------
# Cross-Locus ISM Comparison — SLURM Array Job
#
# Runs ISM optimization for one cell type at one insertion site with multiple
# seeds (random + endogenous).
#
# Usage:
#   sbatch submit_cross_locus.sh <celltype> <insertion_site> <seeds_csv> \
#          [endogenous_json] [rounds] [objective_mode]
#
# Examples:
#   # MHB at pIGLET14a: 5 random + 3 endogenous, 100 rounds
#   sbatch submit_cross_locus.sh "midbrain hindbrain boundary" pIGLET14a \
#       "42,7,512,13,256" endogenous_sequences.json 100
#
#   # Adaxial at MHB_default: 5 random + 3 endogenous
#   sbatch submit_cross_locus.sh "adaxial cell" MHB_default \
#       "42,0,1,123,999" endogenous_sequences_adaxial_cell.json 100
#
# Arguments:
#   celltype         Target cell type (required)
#   insertion_site   One of: MHB_default, pIGLET14a, pIGLET24b (required)
#   seeds_csv        Comma-separated random seeds (required)
#   endogenous_json  Path to endogenous sequences JSON (optional, "" to skip)
#   rounds           ISM optimization rounds (default: 100)
#   objective_mode   Objective function (default: log_gap)
# ---------------------------------------------------------------------------

#SBATCH --time=04:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=100G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"

set -euo pipefail

# --- Argument parsing ---

TARGET="${1:?Usage: $0 <celltype> <insertion_site> <seeds_csv> [endogenous_json] [rounds] [objective_mode]}"
INSERTION_SITE="${2:?Usage: $0 <celltype> <insertion_site> <seeds_csv> [endogenous_json] [rounds] [objective_mode]}"
SEEDS_CSV="${3:?Usage: $0 <celltype> <insertion_site> <seeds_csv> [endogenous_json] [rounds] [objective_mode]}"
ENDOGENOUS_JSON="${4:-}"
ROUNDS="${5:-100}"
OBJECTIVE_MODE="${6:-log_gap}"

# Parse seeds
IFS=',' read -ra SEEDS <<< "$SEEDS_CSV"
NUM_SEEDS=${#SEEDS[@]}

# Clean celltype for directory/job names
CELLTYPE_CLEAN=$(echo "$TARGET" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9]/_/g' | sed 's/__*/_/g' | sed 's/^_//;s/_$//')

# Count endogenous sequences
NUM_ENDOGENOUS=0
if [ -n "$ENDOGENOUS_JSON" ] && [ -f "$ENDOGENOUS_JSON" ]; then
    NUM_ENDOGENOUS=$(python3 -c "import json; print(json.load(open('${ENDOGENOUS_JSON}'))['n_sequences'])")
elif [ -n "$ENDOGENOUS_JSON" ] && [ ! -f "$ENDOGENOUS_JSON" ]; then
    echo "WARNING: Endogenous JSON '$ENDOGENOUS_JSON' not found, running random seeds only"
    ENDOGENOUS_JSON=""
fi

TOTAL_JOBS=$((NUM_SEEDS + NUM_ENDOGENOUS))
ARRAY_MAX=$((TOTAL_JOBS - 1))

# Repository root (use ism-construct worktree)
REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ism-construct"
if [ ! -d "$REPO_ROOT" ]; then
    REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
fi

# Include objective mode in path so log_gap and simple runs don't collide
if [ "$OBJECTIVE_MODE" = "log_gap" ]; then
    SUBDIR="cross-locus"
else
    SUBDIR="cross-locus-${OBJECTIVE_MODE}"
fi
BASE_OUTPUT="/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/${SUBDIR}/${CELLTYPE_CLEAN}/${INSERTION_SITE}"

echo "========================================"
echo "CROSS-LOCUS ISM: ${TARGET} @ ${INSERTION_SITE}"
echo "========================================"
echo "  Seeds: ${SEEDS[*]} (${NUM_SEEDS} random)"
echo "  Endogenous: ${NUM_ENDOGENOUS} sequences"
echo "  Total jobs: ${TOTAL_JOBS} (array 0-${ARRAY_MAX})"
echo "  Rounds: ${ROUNDS}"
echo "  Objective: ${OBJECTIVE_MODE}"
echo "  Output dir: ${BASE_OUTPUT}/"
echo "========================================"

# --- Re-submit as SLURM array job if not already running in one ---

if [ -z "${SLURM_ARRAY_TASK_ID:-}" ]; then
    echo ""
    echo "Not running as SLURM array job. Re-submitting via sbatch..."
    echo ""

    mkdir -p "${BASE_OUTPUT}/logs"

    exec sbatch \
        --job-name="xlocus_${CELLTYPE_CLEAN}_${INSERTION_SITE}" \
        --output="${BASE_OUTPUT}/logs/xlocus_%A_%a.out" \
        --error="${BASE_OUTPUT}/logs/xlocus_%A_%a.err" \
        --array="0-${ARRAY_MAX}" \
        "$0" "$@"
fi

# --- Below here runs inside each SLURM array task ---

# --- Environment setup ---

# Per-task genomepy cache to avoid corruption
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

# NOTE: Do NOT rm -rf ~/.cache/genomepy here — causes race conditions
# when multiple array tasks land on the same node. The per-task
# GENOMEPY_CACHE_DIR/GENOMEPY_CONFIG_DIR env vars are sufficient.

module load anaconda
module load data.science
conda activate gReLu

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

SCRIPT_DIR="${REPO_ROOT}/scripts/cross_locus"
RUNNER="${SCRIPT_DIR}/run_cross_locus_ism.py"

# --- Map array task ID to condition ---

TASK_ID=${SLURM_ARRAY_TASK_ID}

echo "========================================"
echo "CROSS-LOCUS ISM: ${TARGET} @ ${INSERTION_SITE}"
echo "Array Task ID: $TASK_ID"
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Start time: $(date)"
echo "========================================"

if [ $TASK_ID -lt $NUM_SEEDS ]; then
    # --- Random seed conditions ---
    SEED=${SEEDS[$TASK_ID]}
    CONDITION="random_seed${SEED}"
    OUTPUT_DIR="${BASE_OUTPUT}/${CONDITION}"

    echo "Condition: $CONDITION (random seed=$SEED)"
    echo "Output: $OUTPUT_DIR"
    echo ""

    python "$RUNNER" \
        --target_celltype "$TARGET" \
        --insertion_site "$INSERTION_SITE" \
        --seed "$SEED" \
        --rounds "$ROUNDS" \
        --objective_mode "$OBJECTIVE_MODE" \
        --output_dir "$OUTPUT_DIR"
else
    # --- Endogenous sequence conditions ---
    ENDO_IDX=$((TASK_ID - NUM_SEEDS))

    if [ -z "$ENDOGENOUS_JSON" ] || [ ! -f "$ENDOGENOUS_JSON" ]; then
        echo "ERROR: Endogenous JSON not found for task $TASK_ID (endo index $ENDO_IDX)"
        exit 1
    fi

    # Extract gene name and sequence from JSON
    read -r GENE_NAME START_SEQ <<< $(python3 -c "
import json, sys
with open('${ENDOGENOUS_JSON}') as f:
    data = json.load(f)
if ${ENDO_IDX} >= len(data['sequences']):
    print('ERROR: endogenous index ${ENDO_IDX} out of range', file=sys.stderr)
    sys.exit(1)
s = data['sequences'][${ENDO_IDX}]
print(s['gene'], s['sequence'])
")

    CONDITION="endogenous_${GENE_NAME}"
    OUTPUT_DIR="${BASE_OUTPUT}/${CONDITION}"

    echo "Condition: $CONDITION (endogenous gene=${GENE_NAME})"
    echo "Sequence: ${START_SEQ:0:60}..."
    echo "Output: $OUTPUT_DIR"
    echo ""

    python "$RUNNER" \
        --target_celltype "$TARGET" \
        --insertion_site "$INSERTION_SITE" \
        --start_sequence "$START_SEQ" \
        --condition_name "$CONDITION" \
        --rounds "$ROUNDS" \
        --objective_mode "$OBJECTIVE_MODE" \
        --output_dir "$OUTPUT_DIR"
fi

EXIT_CODE=$?

echo ""
echo "========================================"
echo "Job complete at: $(date)"
echo "Exit code: $EXIT_CODE"
echo "Condition: $CONDITION"
echo "Output: $OUTPUT_DIR"
echo "========================================"

exit $EXIT_CODE
