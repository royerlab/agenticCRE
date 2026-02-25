#!/bin/bash
#SBATCH --job-name=debug-opt
#SBATCH --output=logs/debug_optimization_%j.out
#SBATCH --error=logs/debug_optimization_%j.err
#SBATCH --time=2:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4

# ============================================================================
# SLURM Submission Script for Debugging Sequence Optimization
# ============================================================================
#
# Usage:
#   # Submit with defaults
#   sbatch scripts/submit_debug_optimization.sh
#
#   # Submit with custom parameters
#   sbatch scripts/submit_debug_optimization.sh --celltype endoderm --iterations 100
#
#   # Quick test
#   sbatch scripts/submit_debug_optimization.sh --quick
#
# ============================================================================

# Create logs directory if it doesn't exist
mkdir -p logs

# Load environment
module load anaconda
module load data.science
conda activate gReLu

# Set project directory
PROJECT_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-obj-functions"
cd $PROJECT_DIR

# Print job info
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Started: $(date)"
echo "Working directory: $PROJECT_DIR"
echo "=============================================="

# Check GPU
nvidia-smi || echo "No GPU available - will use CPU"

# Run optimization with any passed arguments
python scripts/debug_optimization.py "$@"

echo ""
echo "=============================================="
echo "Completed: $(date)"
echo "=============================================="
