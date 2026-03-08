#!/bin/bash
#SBATCH --job-name=verify-ebfp
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4
#SBATCH --time=3:00:00
#SBATCH --output=results/verify_ebfp_fix/slurm_%j.out
#SBATCH --error=results/verify_ebfp_fix/slurm_%j.err

# Verify EBFP cargo fix: compare SDK decima_optimize against baseline
#
# Usage:
#   # Quick 5-iteration test
#   sbatch scripts/submit_verify_ebfp.sh 5
#
#   # Full 100-iteration test
#   sbatch scripts/submit_verify_ebfp.sh 100

set -euo pipefail

N_ITERS=${1:-5}
REPO_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-sdk-migrate"

echo "============================================"
echo "EBFP Cargo Fix Verification"
echo "Iterations: ${N_ITERS}"
echo "Job ID: ${SLURM_JOB_ID}"
echo "Node: $(hostname)"
echo "Date: $(date)"
echo "============================================"

# Setup environment
module load anaconda
module load data.science
conda activate gReLu

# Ensure results directory exists
mkdir -p "${REPO_DIR}/results/verify_ebfp_fix"

# Run verification
cd "${REPO_DIR}"
python scripts/verify_ebfp_fix.py --iterations "${N_ITERS}"

echo ""
echo "Job completed at $(date)"
