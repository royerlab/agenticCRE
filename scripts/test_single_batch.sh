#!/bin/bash
################################################################################
# Test Single Batch - Quick Validation
#
# This script tests the prediction pipeline with just batch 0 (first 512 genes)
# to validate the workflow before submitting the full 49-job array.
#
# Usage:
#     bash scripts/test_single_batch.sh
#
# Expected output:
#     results/all_promoters_analysis/batches/batch_000.npz
#
# Author: Claude Code & Computational Biology Team
# Date: 2025-12-12
################################################################################

set -e  # Exit on error

CHECKPOINT_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
OUTPUT_DIR="results/all_promoters_analysis"

echo "================================================================================"
echo "                          TESTING SINGLE BATCH"
echo "================================================================================"
echo ""
echo "This will test batch 0 (first 512 genes) to validate the workflow."
echo ""
echo "Configuration:"
echo "  Checkpoint: $CHECKPOINT_DIR"
echo "  Output: $OUTPUT_DIR"
echo "  Batch: 0 (genes 0-511)"
echo ""
echo "================================================================================"
echo ""

# Check if conda is available
if ! command -v conda &> /dev/null; then
    echo "Warning: conda not found in PATH. Trying to source ~/.bashrc..."
    source ~/.bashrc
fi

# Activate environment
echo "Activating gReLu environment..."
conda activate gReLu || { echo "Error: Failed to activate gReLu environment"; exit 1; }

echo "Python: $(which python)"
echo ""

# Run test
echo "Running prediction for batch 0..."
echo ""

/home/yang-joon.kim/.conda/envs/gReLu/bin/python3 scripts/predict_single_batch.py \
    --checkpoint "$CHECKPOINT_DIR" \
    --output "$OUTPUT_DIR" \
    --batch-idx 0 \
    --batch-size 512

EXIT_CODE=$?

echo ""
echo "================================================================================"
echo "                          TEST COMPLETE"
echo "================================================================================"
echo ""

if [ $EXIT_CODE -eq 0 ]; then
    echo "✓ Test successful!"
    echo ""
    echo "Output file:"
    ls -lh "$OUTPUT_DIR/batches/batch_000.npz"
    echo ""
    echo "Next steps:"
    echo "  1. Verify batch file was created"
    echo "  2. Submit full 49-job array: sbatch scripts/submit_parallel_prediction.sh"
else
    echo "❌ Test failed with exit code $EXIT_CODE"
    echo ""
    echo "Check error messages above for details."
fi

echo ""
echo "================================================================================"

exit $EXIT_CODE
