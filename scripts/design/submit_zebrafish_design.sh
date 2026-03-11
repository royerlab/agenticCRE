#!/bin/bash
#SBATCH --job-name=muscle_zf_decima
#SBATCH --output=reports/muscle_promoters_decima_zf/slurm_%j.log
#SBATCH --error=reports/muscle_promoters_decima_zf/slurm_%j.err
#SBATCH --time=04:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G

# Print job information
echo "=========================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Job Name: $SLURM_JOB_NAME"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "=========================================="
echo ""

# Change to project directory
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Initialize conda
eval "$(/home/yang-joon.kim/miniconda3/bin/conda shell.bash hook)"

# Activate gReLu environment
conda activate gReLu

# Verify environment
echo "Python: $(which python)"
echo "gReLU version: $(python -c 'import grelu; print(grelu.__version__)' 2>/dev/null || echo 'Not found')"
echo "CUDA available: $(python -c 'import torch; print(torch.cuda.is_available())')"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader)"
echo ""

# Run zebrafish-specific approach
echo "=========================================="
echo "RUNNING ZEBRAFISH-SPECIFIC APPROACH"
echo "=========================================="
echo ""

python scripts/design/design_muscle_enhancer_zebrafish.py

exit_code=$?

echo ""
echo "=========================================="
echo "Job completed with exit code: $exit_code"
echo "End Time: $(date)"
echo "=========================================="

exit $exit_code
