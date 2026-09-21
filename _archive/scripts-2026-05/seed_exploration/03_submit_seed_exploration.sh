#!/bin/bash
# ---------------------------------------------------------------------------
# Seed Sequence Exploration — Parameterized SLURM Array Job
#
# Usage:
#   sbatch 03_submit_seed_exploration.sh <celltype> <seeds_csv> [endogenous_json] [output_suffix]
#
# Examples:
#   # MHB round 1: 5 random seeds + 3 endogenous
#   sbatch 03_submit_seed_exploration.sh "midbrain hindbrain boundary" \
#       "42,0,1,123,999" endogenous_sequences_midbrain_hindbrain_boundary.json
#
#   # MHB round 2: 8 more random seeds only
#   sbatch 03_submit_seed_exploration.sh "midbrain hindbrain boundary" \
#       "7,13,37,77,256,512,777,2024" "" "extended-seeds"
#
#   # Adaxial cell: 5 random seeds + 3 endogenous
#   sbatch 03_submit_seed_exploration.sh "adaxial cell" \
#       "42,0,1,123,999" endogenous_sequences_adaxial_cell.json
#
# Arguments:
#   celltype         Target cell type (required)
#   seeds_csv        Comma-separated random seeds (required)
#   endogenous_json  Path to endogenous sequences JSON (optional, skip if "")
#   output_suffix    Optional suffix for output dir (e.g., "extended-seeds")
#
# The script auto-computes SLURM array size from seed count + endogenous count.
# ---------------------------------------------------------------------------

# --- Parse arguments (before SBATCH, these are handled at sbatch time) ---
# SBATCH directives are set dynamically via --export and --array below.
# We use a wrapper approach: this script is called by sbatch with args.

#SBATCH --time=04:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=100G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"

set -euo pipefail

# --- Argument parsing ---

TARGET="${1:?Usage: $0 <celltype> <seeds_csv> [endogenous_json] [output_suffix]}"
SEEDS_CSV="${2:?Usage: $0 <celltype> <seeds_csv> [endogenous_json] [output_suffix]}"
ENDOGENOUS_JSON="${3:-}"
OUTPUT_SUFFIX="${4:-}"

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

# Determine output directory name
if [ -n "$OUTPUT_SUFFIX" ]; then
    DIR_NAME="seed-exploration-${CELLTYPE_CLEAN}-${OUTPUT_SUFFIX}"
else
    DIR_NAME="seed-exploration-${CELLTYPE_CLEAN}"
fi

echo "========================================"
echo "SEED EXPLORATION: ${TARGET}"
echo "========================================"
echo "  Seeds: ${SEEDS[*]} (${NUM_SEEDS} random)"
echo "  Endogenous: ${NUM_ENDOGENOUS} sequences"
echo "  Total jobs: ${TOTAL_JOBS} (array 0-${ARRAY_MAX})"
echo "  Output dir: results/${DIR_NAME}/"
echo "  Job name: seed_exp_${CELLTYPE_CLEAN}"
echo "========================================"

# Validate we're running under SLURM or in array mode
if [ -z "${SLURM_ARRAY_TASK_ID:-}" ]; then
    echo ""
    echo "Not running as SLURM array job. Re-submitting via sbatch..."
    echo ""

    # Use worktree if available (has 02_evolve_with_start_sequence.py), otherwise main repo
    REPO_ROOT_WORKTREE="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration"
    REPO_ROOT_MAIN="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
    if [ -d "$REPO_ROOT_WORKTREE" ]; then
        REPO_ROOT="$REPO_ROOT_WORKTREE"
    else
        REPO_ROOT="$REPO_ROOT_MAIN"
    fi
    BASE_OUTPUT="${REPO_ROOT}/results/${DIR_NAME}"
    mkdir -p "${BASE_OUTPUT}/logs"

    exec sbatch \
        --job-name="seed_exp_${CELLTYPE_CLEAN}" \
        --output="${BASE_OUTPUT}/logs/seed_explore_%A_%a.out" \
        --error="${BASE_OUTPUT}/logs/seed_explore_%A_%a.err" \
        --array="0-${ARRAY_MAX}" \
        "$0" "$@"
fi

# --- Below here runs inside each SLURM array task ---

# --- Environment setup ---

export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

# Pre-cleanup to avoid corruption
rm -rf ~/.local/share/genomepy
rm -rf ~/.cache/genomepy

module load anaconda
module load data.science
conda activate gReLu

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

# --- Paths (absolute to avoid SLURM BASH_SOURCE issues) ---

# Use worktree if available (has 02_evolve_with_start_sequence.py), otherwise main repo
REPO_ROOT_WORKTREE="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration"
REPO_ROOT_MAIN="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
if [ -d "$REPO_ROOT_WORKTREE" ]; then
    REPO_ROOT="$REPO_ROOT_WORKTREE"
else
    REPO_ROOT="$REPO_ROOT_MAIN"
fi
SCRIPT_DIR="${REPO_ROOT}/scripts/seed_exploration"

# the baseline's verified evolution script (local copy)
EVOLVE_SCRIPT="/hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/00_evolve_combined.py"

# Our fork with --start_sequence support
EVOLVE_CUSTOM="${SCRIPT_DIR}/02_evolve_with_start_sequence.py"

# Model + data
MODEL_DIR="/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
DATA_DIR="/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/data/celltypes_chrom_split_v1"

# Base output
BASE_OUTPUT="${REPO_ROOT}/results/${DIR_NAME}"

# Common parameters
TIMEPOINT="16hpf"
ROUNDS=100
PATIENCE=50
MIN_IMPROVEMENT=0.001

# Create log directory
mkdir -p "${BASE_OUTPUT}/logs"

# --- Map array task ID to condition ---

TASK_ID=${SLURM_ARRAY_TASK_ID}

echo "========================================"
echo "SEED EXPLORATION: ${TARGET}"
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
    mkdir -p "$OUTPUT_DIR"

    echo "Condition: $CONDITION (random seed=$SEED)"
    echo "Output: $OUTPUT_DIR"
    echo ""

    python "$EVOLVE_SCRIPT" \
        --device 0 \
        --model_dir "$MODEL_DIR" \
        --data_dir "$DATA_DIR" \
        --output_dir "$OUTPUT_DIR" \
        --target_celltype "$TARGET" \
        --timepoint "$TIMEPOINT" \
        --seed "$SEED" \
        --rounds "$ROUNDS" \
        --sequence_length 200 \
        --early_stopping_patience "$PATIENCE" \
        --min_improvement "$MIN_IMPROVEMENT"
else
    # --- Endogenous sequence conditions ---
    ENDO_IDX=$((TASK_ID - NUM_SEEDS))

    if [ -z "$ENDOGENOUS_JSON" ] || [ ! -f "$ENDOGENOUS_JSON" ]; then
        echo "ERROR: Endogenous JSON not found for task $TASK_ID (endo index $ENDO_IDX)"
        echo "Expected: $ENDOGENOUS_JSON"
        exit 1
    fi

    # Extract gene name and sequence from JSON using python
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
    mkdir -p "$OUTPUT_DIR"

    echo "Condition: $CONDITION (endogenous gene=${GENE_NAME})"
    echo "Sequence: ${START_SEQ:0:60}..."
    echo "Output: $OUTPUT_DIR"
    echo ""

    python "$EVOLVE_CUSTOM" \
        --device 0 \
        --model_dir "$MODEL_DIR" \
        --data_dir "$DATA_DIR" \
        --output_dir "$OUTPUT_DIR" \
        --target_celltype "$TARGET" \
        --timepoint "$TIMEPOINT" \
        --start_sequence "$START_SEQ" \
        --condition_name "$CONDITION" \
        --rounds "$ROUNDS" \
        --sequence_length 200 \
        --early_stopping_patience "$PATIENCE" \
        --min_improvement "$MIN_IMPROVEMENT"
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
