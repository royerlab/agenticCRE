#!/bin/bash
# ---------------------------------------------------------------------------
# Sequence Length Effect Experiment — Single GPU SLURM Job
#
# Runs ~21 forward predictions through Decima to test whether concatenating
# multiple optimized 200bp MHB enhancers increases cell-type specificity.
#
# Usage:
#   sbatch scripts/sequence_length/02_submit_length_experiment.sh [summary_csv]
#
# Arguments:
#   summary_csv  Path to seed exploration summary CSV (optional, has default)
# ---------------------------------------------------------------------------

#SBATCH --job-name=len_effect_mhb
#SBATCH --time=01:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"
#SBATCH --output=results/sequence-length-mhb/logs/length_experiment_%j.out
#SBATCH --error=results/sequence-length-mhb/logs/length_experiment_%j.err

set -euo pipefail

# --- Paths ---

REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"

# Summary CSV — check worktree (combined) first, fall back to main repo
WORKTREE_CSV="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-mhb-combined/figures/seed_exploration_summary.csv"
MAIN_CSV="${REPO_ROOT}/results/seed-exploration-mhb/figures/seed_exploration_summary.csv"

if [ -n "${1:-}" ]; then
    SUMMARY_CSV="$1"
elif [ -f "$WORKTREE_CSV" ]; then
    SUMMARY_CSV="$WORKTREE_CSV"
elif [ -f "$MAIN_CSV" ]; then
    SUMMARY_CSV="$MAIN_CSV"
else
    echo "ERROR: No summary CSV found. Provide as argument."
    exit 1
fi

OUTPUT_DIR="${REPO_ROOT}/results/sequence-length-mhb/predictions"
SCRIPT="${REPO_ROOT}/scripts/sequence_length/01_predict_concatenated_lengths.py"

# --- Environment setup ---

export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}"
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

# --- Create output directories ---

mkdir -p "$OUTPUT_DIR"
mkdir -p "${REPO_ROOT}/results/sequence-length-mhb/logs"

# --- Run ---

echo "========================================"
echo "SEQUENCE LENGTH EFFECT EXPERIMENT"
echo "========================================"
echo "  Job ID:      $SLURM_JOB_ID"
echo "  Node:        $(hostname)"
echo "  GPU:         $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "  Summary CSV: $SUMMARY_CSV"
echo "  Output dir:  $OUTPUT_DIR"
echo "  Start time:  $(date)"
echo "========================================"
echo ""

python "$SCRIPT" \
    --summary-csv "$SUMMARY_CSV" \
    --output-dir "$OUTPUT_DIR" \
    --n-top 5

EXIT_CODE=$?

echo ""
echo "========================================"
echo "Job complete at: $(date)"
echo "Exit code: $EXIT_CODE"
echo "Output: $OUTPUT_DIR"
echo "========================================"

exit $EXIT_CODE
