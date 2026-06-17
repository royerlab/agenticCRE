#!/bin/bash
#SBATCH --job-name=mhb_mingap
#SBATCH --output=reports/mhb_min_gap/slurm_%j.out
#SBATCH --error=reports/mhb_min_gap/slurm_%j.err
#SBATCH --time=08:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G

# ============================================================
# MHB Enhancer Design: Min-Gap Objective (Schema 3)
# ============================================================
# score = target_mean - lambda * mean(top_3_background)
# Same starting sequence (grelu seed=42), same iterations (100)
# ============================================================

echo "=============================================="
echo "MHB Min-Gap Design (Schema 3)"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "=============================================="
echo ""

PROJECT_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
: "${DECIMA_CHECKPOINT_DIR:?set DECIMA_CHECKPOINT_DIR (see docs/reference/DATA.md)}"

# Create directories
mkdir -p $PROJECT_DIR/reports/mhb_min_gap
mkdir -p $PROJECT_DIR/results/mhb_min_gap

# Environment setup
source /etc/profile.d/modules.sh
module load anaconda
module load data.science
eval "$(conda shell.bash hook)"
conda activate gReLu

echo "Environment check:"
python --version
nvidia-smi --query-gpu=name,memory.total --format=csv
echo ""

cd $PROJECT_DIR

python scripts/run-ISM/run_mhb_min_gap.py

exit_code=$?

echo ""
echo "=============================================="
echo "Job completed with exit code: $exit_code"
echo "End Time: $(date)"
echo "=============================================="

exit $exit_code
