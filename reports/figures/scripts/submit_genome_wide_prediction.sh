#!/bin/bash
#SBATCH --job-name=genome_wide_promoters
#SBATCH --output=reports/genome_wide_%j.log
#SBATCH --error=reports/genome_wide_%j.err
#SBATCH --time=12:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=64G
#SBATCH --cpus-per-task=8

################################################################################
# Genome-Wide Promoter Activity Prediction - SLURM Job Script
#
# This script submits a complete genome-wide promoter analysis pipeline to SLURM.
# It runs both the prediction and clustering analysis steps sequentially.
#
# Usage:
#     sbatch scripts/submit_genome_wide_prediction.sh /path/to/zebrafish.gtf
#
# Arguments:
#     $1: Path to zebrafish GTF annotation file (required)
#
# Example:
#     sbatch scripts/submit_genome_wide_prediction.sh \
#         /data/Danio_rerio.GRCz11.110.gtf
#
# Resources:
#     - Time: 12 hours
#     - GPU: 1× GPU (for DanioDecima predictions)
#     - Memory: 64GB RAM
#     - CPUs: 8 cores
#
# Outputs:
#     - results/genome_wide_promoters/: All prediction and clustering results
#     - reports/genome_wide_{job_id}.log: Standard output
#     - reports/genome_wide_{job_id}.err: Standard error
#
# Author: Claude Code & Computational Biology Team
# Date: 2025-12-10
################################################################################

set -e  # Exit on error
set -u  # Exit on undefined variable
set -o pipefail  # Exit on pipe failure

# Check for GTF argument
if [ $# -lt 1 ]; then
    echo "Error: GTF file path required"
    echo "Usage: sbatch scripts/submit_genome_wide_prediction.sh /path/to/zebrafish.gtf"
    exit 1
fi

GTF_PATH="$1"

# Configuration
CHECKPOINT_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
OUTPUT_DIR="results/genome_wide_promoters"
BATCH_SIZE=512
DEVICE="cuda"

# Print job information
echo "================================================================================"
echo "                   GENOME-WIDE PROMOTER ANALYSIS JOB"
echo "================================================================================"
echo ""
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Started: $(date)"
echo ""
echo "Configuration:"
echo "  GTF file: $GTF_PATH"
echo "  Checkpoint: $CHECKPOINT_DIR"
echo "  Output: $OUTPUT_DIR"
echo "  Batch size: $BATCH_SIZE"
echo "  Device: $DEVICE"
echo ""
echo "================================================================================"

# Check if GTF file exists
if [ ! -f "$GTF_PATH" ]; then
    echo "Error: GTF file not found: $GTF_PATH"
    exit 1
fi

# Check if checkpoint directory exists
if [ ! -d "$CHECKPOINT_DIR" ]; then
    echo "Error: Checkpoint directory not found: $CHECKPOINT_DIR"
    exit 1
fi

# Create output directories
mkdir -p "$OUTPUT_DIR"
mkdir -p reports

# Activate conda environment
echo ""
echo "Activating conda environment..."
source ~/.bashrc
conda activate gReLu || { echo "Error: Failed to activate gReLu environment"; exit 1; }

echo "Python: $(which python)"
echo "Python version: $(python --version)"
echo ""

# Check GPU availability
if command -v nvidia-smi &> /dev/null; then
    echo "GPU Information:"
    nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader
    echo ""
fi

################################################################################
# STEP 1: Run genome-wide prediction
################################################################################

echo "================================================================================"
echo "STEP 1: GENOME-WIDE PREDICTION"
echo "================================================================================"
echo ""

START_PREDICTION=$(date +%s)

python scripts/run_genome_wide_prediction.py \
    --gtf "$GTF_PATH" \
    --checkpoint "$CHECKPOINT_DIR" \
    --output "$OUTPUT_DIR" \
    --batch-size "$BATCH_SIZE" \
    --device "$DEVICE" \
    --resume

PREDICTION_EXIT_CODE=$?
END_PREDICTION=$(date +%s)
PREDICTION_TIME=$((END_PREDICTION - START_PREDICTION))

echo ""
echo "Prediction step completed in $((PREDICTION_TIME / 60)) minutes"

if [ $PREDICTION_EXIT_CODE -ne 0 ]; then
    echo "Error: Prediction step failed with exit code $PREDICTION_EXIT_CODE"
    exit $PREDICTION_EXIT_CODE
fi

################################################################################
# STEP 2: Run clustering analysis
################################################################################

echo ""
echo "================================================================================"
echo "STEP 2: CLUSTERING ANALYSIS"
echo "================================================================================"
echo ""

START_CLUSTERING=$(date +%s)

python scripts/analyze_promoter_clusters.py \
    --activity-matrix "$OUTPUT_DIR/promoter_activity_matrix.csv" \
    --gene-metadata "$OUTPUT_DIR/gene_metadata.csv" \
    --output "$OUTPUT_DIR/cluster_analysis" \
    --k-min 5 \
    --k-max 50 \
    --heatmap-genes 1000

CLUSTERING_EXIT_CODE=$?
END_CLUSTERING=$(date +%s)
CLUSTERING_TIME=$((END_CLUSTERING - START_CLUSTERING))

echo ""
echo "Clustering step completed in $((CLUSTERING_TIME / 60)) minutes"

if [ $CLUSTERING_EXIT_CODE -ne 0 ]; then
    echo "Error: Clustering step failed with exit code $CLUSTERING_EXIT_CODE"
    exit $CLUSTERING_EXIT_CODE
fi

################################################################################
# FINAL SUMMARY
################################################################################

TOTAL_TIME=$((END_CLUSTERING - START_PREDICTION))

echo ""
echo "================================================================================"
echo "                            JOB COMPLETE"
echo "================================================================================"
echo ""
echo "Finished: $(date)"
echo ""
echo "Timing:"
echo "  Prediction: $((PREDICTION_TIME / 60)) minutes"
echo "  Clustering: $((CLUSTERING_TIME / 60)) minutes"
echo "  Total: $((TOTAL_TIME / 60)) minutes"
echo ""
echo "Output files:"
echo "  - Gene metadata: $OUTPUT_DIR/gene_metadata.csv"
echo "  - Promoter sequences: $OUTPUT_DIR/promoter_sequences.fa"
echo "  - Activity matrix: $OUTPUT_DIR/promoter_activity_matrix.csv"
echo "  - Cluster assignments: $OUTPUT_DIR/cluster_analysis/*_clusters.csv"
echo "  - Visualizations: $OUTPUT_DIR/cluster_analysis/figures/"
echo ""
echo "================================================================================"

# Exit successfully
exit 0
