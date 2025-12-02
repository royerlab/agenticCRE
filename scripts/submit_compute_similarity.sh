#!/bin/bash
#SBATCH --job-name=compute_similarity
#SBATCH --output=reports/similarity_computation_%j.log
#SBATCH --error=reports/similarity_computation_%j.err
#SBATCH --time=01:00:00
#SBATCH --partition=cpu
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
echo "Environment: $CONDA_DEFAULT_ENV"
echo ""

# Run similarity computation
echo "=========================================="
echo "COMPUTING CELLTYPE SIMILARITY"
echo "=========================================="
echo ""

python scripts/compute_zebrahub_similarity.py

exit_code=$?

echo ""
echo "=========================================="
echo "Job completed with exit code: $exit_code"
echo "End Time: $(date)"
echo "=========================================="

exit $exit_code
