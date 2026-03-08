#!/bin/bash
# ---------------------------------------------------------------------------
# Sequence Length Effect — Log-Gap Optimized Sequences
#
# Same experiment as 02_submit_length_experiment.sh but using log-gap
# optimized sequences from the obj-functions branch seed exploration.
#
# Resource budget based on simple-gap run (job 27988799):
#   Actual: 40s wall, 2.4GB RAM, 14s CPU → generous margins below
#
# Usage:
#   sbatch scripts/sequence_length/04_submit_log_gap_length.sh
# ---------------------------------------------------------------------------

#SBATCH --job-name=len_log_gap
#SBATCH --time=00:10:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"
#SBATCH --output=results/sequence-length-mhb-log-gap/logs/length_experiment_%j.out
#SBATCH --error=results/sequence-length-mhb-log-gap/logs/length_experiment_%j.err

set -euo pipefail

# --- Paths ---

REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration"

SUMMARY_CSV="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-obj-functions/results/seed-exploration-log-gap-midbrain_hindbrain_boundary/figures/seed_exploration_summary.csv"
OUTPUT_DIR="${REPO_ROOT}/results/sequence-length-mhb-log-gap/predictions"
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
mkdir -p "${REPO_ROOT}/results/sequence-length-mhb-log-gap/logs"

# --- Run ---

echo "========================================"
echo "SEQUENCE LENGTH EFFECT — LOG-GAP SEEDS"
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
