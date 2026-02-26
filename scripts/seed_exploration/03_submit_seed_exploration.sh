#!/bin/bash
#SBATCH --job-name=seed_explore_mhb
#SBATCH --output=results/seed-exploration-mhb/logs/seed_explore_%A_%a.out
#SBATCH --error=results/seed-exploration-mhb/logs/seed_explore_%A_%a.err
#SBATCH --time=04:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=100G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"
#SBATCH --array=0-7

# ---------------------------------------------------------------------------
# Seed Sequence Exploration for midbrain_hindbrain_boundary
#
# Array jobs:
#   0: seed_42   (random, grelu seed=42 — baseline control)
#   1: seed_0    (random, grelu seed=0)
#   2: seed_1    (random, grelu seed=1)
#   3: seed_123  (random, grelu seed=123)
#   4: seed_999  (random, grelu seed=999)
#   5: endogenous gene 0 (from endogenous_sequences.json)
#   6: endogenous gene 1 (from endogenous_sequences.json)
#   7: endogenous gene 2 (from endogenous_sequences.json)
#
# All use Human_Decima_0 checkpoint, 100 rounds, patience=50
# ---------------------------------------------------------------------------

set -euo pipefail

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

REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
SCRIPT_DIR="${REPO_ROOT}/scripts/seed_exploration"

# Mathias' verified evolution script (local copy)
EVOLVE_SCRIPT="/hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/00_evolve_combined.py"

# Our fork with --start_sequence support
EVOLVE_CUSTOM="${SCRIPT_DIR}/02_evolve_with_start_sequence.py"

# Endogenous sequences JSON
ENDOGENOUS_JSON="${SCRIPT_DIR}/endogenous_sequences.json"

# Model + data
MODEL_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
DATA_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/data/celltypes_chrom_split_v1"

# Base output
BASE_OUTPUT="${REPO_ROOT}/results/seed-exploration-mhb"

# Common parameters
TARGET="midbrain hindbrain boundary"
TIMEPOINT="16hpf"
ROUNDS=100
PATIENCE=50
MIN_IMPROVEMENT=0.001

# Create log directory
mkdir -p "${BASE_OUTPUT}/logs"

# --- Map array task ID to condition ---

TASK_ID=${SLURM_ARRAY_TASK_ID}

echo "========================================"
echo "SEED EXPLORATION: midbrain_hindbrain_boundary"
echo "Array Task ID: $TASK_ID"
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Start time: $(date)"
echo "========================================"

if [ $TASK_ID -lt 5 ]; then
    # --- Random seed conditions (0-4) ---
    SEEDS=(42 0 1 123 999)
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
    # --- Endogenous sequence conditions (5-7) ---
    ENDO_IDX=$((TASK_ID - 5))

    if [ ! -f "$ENDOGENOUS_JSON" ]; then
        echo "ERROR: $ENDOGENOUS_JSON not found."
        echo "Run 01_prepare_endogenous_sequences.py first."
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
