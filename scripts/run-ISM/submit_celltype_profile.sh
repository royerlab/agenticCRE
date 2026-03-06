#!/bin/bash
#SBATCH --job-name=ct_profile
#SBATCH --output=reports/celltype_profile/slurm_%j.out
#SBATCH --error=reports/celltype_profile/slurm_%j.err
#SBATCH --time=01:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G

# ============================================================
# Compare per-celltype prediction profiles
# Quick job: just 3 forward passes through the model
# ============================================================

echo "=============================================="
echo "Celltype Profile Comparison"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "=============================================="
echo ""

PROJECT_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-obj-functions

mkdir -p $PROJECT_DIR/reports/celltype_profile
mkdir -p $PROJECT_DIR/results/celltype_profile_comparison

source /etc/profile.d/modules.sh
module load anaconda
module load data.science
eval "$(conda shell.bash hook)"
conda activate gReLu

cd $PROJECT_DIR

python scripts/run-ISM/analyze_celltype_profiles.py

exit_code=$?

echo ""
echo "=============================================="
echo "Job completed with exit code: $exit_code"
echo "End Time: $(date)"
echo "=============================================="

exit $exit_code
