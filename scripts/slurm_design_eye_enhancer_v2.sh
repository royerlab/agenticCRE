#!/bin/bash
#SBATCH --job-name=eye_enhancer_v2
#SBATCH --output=logs/eye_enhancer_v2_%j.out
#SBATCH --error=logs/eye_enhancer_v2_%j.err
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=6:00:00

# Eye-Specific Enhancer Design V2 - SLURM Job Script
# Target: optic cup at 24hpf
# Method: Similarity-Weighted ISM

echo "=============================================="
echo "Eye-Specific Enhancer Design V2"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Start time: $(date)"
echo ""

# Load required modules
module purge
module load anaconda
module load data.science
module load cuda/12.1

# Activate conda environment
conda activate gReLu

# Set project directory
PROJECT_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
cd $PROJECT_DIR

# Create logs directory if it doesn't exist
mkdir -p logs

# Set environment variables
export DECIMA_CHECKPOINT_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Create unique cache directory for this run to avoid corruption
RUN_ID=$(date +%Y%m%d_%H%M%S)_$SLURM_JOB_ID
export GENOMEPY_DATA="/hpc/mydata/yang-joon.kim/cache/genomepy/${RUN_ID}"
mkdir -p $GENOMEPY_DATA

echo "Environment:"
echo "  Python: $(which python)"
echo "  CUDA_VISIBLE_DEVICES: $CUDA_VISIBLE_DEVICES"
echo "  DECIMA_CHECKPOINT_DIR: $DECIMA_CHECKPOINT_DIR"
echo "  GENOMEPY_DATA: $GENOMEPY_DATA"
echo ""

# Run the design script
echo "Running eye enhancer design V2..."
python scripts/design_eye_enhancer_v2.py

# Print completion status
EXIT_CODE=$?
if [ $EXIT_CODE -eq 0 ]; then
    echo ""
    echo "=============================================="
    echo "Job completed successfully!"
    echo "=============================================="
    echo "Output directory: results/eye_enhancer_24hpf_agentV2/"
else
    echo ""
    echo "=============================================="
    echo "Job failed with exit code: $EXIT_CODE"
    echo "=============================================="
fi

echo "End time: $(date)"
