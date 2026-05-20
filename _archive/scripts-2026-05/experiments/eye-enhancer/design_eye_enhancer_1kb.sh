#!/bin/bash
#SBATCH --job-name=eye_1kb
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus=1
#SBATCH --mem=64G
#SBATCH --time=96:00:00
#SBATCH --output=logs/eye_1kb_%j.out
#SBATCH --error=logs/eye_1kb_%j.err

# ============================================================================
# Design 1000bp Eye-Specific Enhancer at 24hpf
# ============================================================================
#
# This script runs a larger-scale optimization:
# - 1000bp sequence (5x longer than previous 200bp)
# - 100 iterations max (reduced for initial testing)
# - Early stopping enabled (patience=10, min_improvement=0.001)
#
# Computational estimates:
# - 1000bp = 3000 mutations tested per iteration (1000 pos × 3 bases)
# - Worst case: ~40+ hours
# - With early stopping (expected): 12-20 hours
# - Time limit set to 96 hours for safety margin
#
# Resources increased from previous design:
# - Memory: 64G (was 32G) for longer sequences
# - Time: 96h for extended optimization
# ============================================================================

echo "=============================================="
echo "1000bp Eye-Specific Enhancer Design"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Target: optic cup at 24hpf"
echo "Sequence length: 1000 bp"
echo "Max iterations: 100"
echo "Early stopping: patience=10, min_improvement=0.001"
echo "Timestamp: $(date)"
echo "=============================================="

# Load modules
module purge
module load anaconda/25.3.1
module load cuda/12.1

# Activate conda environment
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Set temporary cache directory to avoid diskcache issues
export XDG_CACHE_HOME=/tmp/cache_$SLURM_JOB_ID
mkdir -p $XDG_CACHE_HOME

# Create logs directory if needed
mkdir -p logs

# Show environment info
echo ""
echo "Environment check:"
python --version
which python
nvidia-smi --query-gpu=name,memory.total --format=csv
echo ""

# Create output directory
OUTPUT_DIR="results/eye_enhancer_24hpf_1kb"
mkdir -p "$OUTPUT_DIR"

# Run design script
echo "Starting 1000bp optimization for optic cup at 24hpf..."
echo "This may take 12-24 hours. Monitor with: tail -f logs/eye_1kb_$SLURM_JOB_ID.out"
echo ""

python scripts/design_eye_enhancer_1kb.py

EXIT_CODE=$?

echo ""
echo "=============================================="
echo "Job Completed: $(date)"
echo "Exit code: $EXIT_CODE"
echo "=============================================="

# Cleanup
rm -rf $XDG_CACHE_HOME

exit $EXIT_CODE
