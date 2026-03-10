#!/bin/bash
#SBATCH --job-name=pred_2kb
#SBATCH --array=0-48  # 49 jobs total
#SBATCH --output=reports/pred_2kb_%A_%a.log
#SBATCH --error=reports/pred_2kb_%A_%a.err
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --constraint="[a100|h100|h200]"
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4
#SBATCH --time=02:00:00

################################################################################
# Parallelized Genome-Wide Promoter Prediction (2kb) - SLURM Array Job
#
# This script submits 49 parallel jobs to predict activity for all 25,048 genes
# across 304 celltype-timepoint tasks using DanioDecima model.
# Uses 2kb promoter sequences (upstream of TSS).
#
# Usage:
#     sbatch scripts/submit_2kb_prediction.sh
#
# Each job processes 512 genes (one batch) with independent checkpointing.
# Jobs can be rerun individually if they fail.
#
# Monitoring:
#     squeue -u $USER --array
#     ls -1 results/all_promoters_2kb_analysis/batches/*.npz | wc -l
#
# Author: Claude Code & Computational Biology Team
# Date: 2026-01-29
################################################################################

set -e  # Exit on error
set -o pipefail  # Exit on pipe failure

# ==============================================================================
# GENOMEPY CACHE ISOLATION (CRITICAL!)
# Must be set BEFORE loading any modules to prevent cache corruption
# ==============================================================================

# Create per-job isolated cache directories in $TMPDIR (node-local storage)
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"

# Clear any existing corrupted caches (safety cleanup)
rm -rf ~/.local/share/genomepy 2>/dev/null || true
rm -rf ~/.cache/genomepy 2>/dev/null || true
rm -rf /tmp/genomepy* 2>/dev/null || true
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR" 2>/dev/null || true

# Create fresh per-job cache directories
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

# Unset XDG_CACHE_HOME to prevent conflicts
unset XDG_CACHE_HOME

# Configuration
CHECKPOINT_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
OUTPUT_DIR="results/all_promoters_2kb_analysis"
BATCH_IDX=$SLURM_ARRAY_TASK_ID

# Print job info
echo "================================================================================"
echo "                   GENOME-WIDE PREDICTION (2KB) - BATCH $BATCH_IDX"
echo "================================================================================"
echo ""
echo "Job ID: $SLURM_JOB_ID"
echo "Array Job ID: ${SLURM_ARRAY_JOB_ID:-N/A}"
echo "Array Task ID: $SLURM_ARRAY_TASK_ID"
echo "Node: $SLURM_NODELIST"
echo "Started: $(date)"
echo ""
echo "Configuration:"
echo "  Checkpoint: $CHECKPOINT_DIR"
echo "  Output: $OUTPUT_DIR"
echo "  Batch index: $BATCH_IDX"
echo "  Promoter length: 2kb"
echo "  Genomepy cache: $GENOMEPY_CACHE_DIR"
echo ""
echo "================================================================================"

# Load required modules
echo ""
echo "Loading modules..."
module purge
module load anaconda/25.3.1
module load cuda/12.1

# Activate environment
echo "Activating gReLu environment..."
conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu || { echo "Error: Failed to activate gReLu environment"; exit 1; }

echo "Python: $(which python)"
echo "Python version: $(python --version)"
echo ""

# Check GPU
if command -v nvidia-smi &> /dev/null; then
    echo "GPU Information:"
    nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader
    echo ""
fi

# Run prediction for this batch
echo "================================================================================"
echo "RUNNING PREDICTION"
echo "================================================================================"
echo ""

START_TIME=$(date +%s)

python scripts/predict_single_batch.py \
    --checkpoint "$CHECKPOINT_DIR" \
    --output "$OUTPUT_DIR" \
    --batch-idx "$BATCH_IDX" \
    --batch-size 512

EXIT_CODE=$?
END_TIME=$(date +%s)
ELAPSED=$((END_TIME - START_TIME))

echo ""
echo "================================================================================"
echo "                            BATCH $BATCH_IDX SUMMARY"
echo "================================================================================"
echo ""
echo "Finished: $(date)"
echo "Exit code: $EXIT_CODE"
echo "Elapsed time: $((ELAPSED / 60)) minutes $((ELAPSED % 60)) seconds"
echo ""

if [ $EXIT_CODE -eq 0 ]; then
    echo "✓ Batch $BATCH_IDX completed successfully"
else
    echo "❌ Batch $BATCH_IDX failed with exit code $EXIT_CODE"
fi

echo ""
echo "================================================================================"

exit $EXIT_CODE
