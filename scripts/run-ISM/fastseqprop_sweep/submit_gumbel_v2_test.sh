#!/bin/bash
#SBATCH --job-name=gumbel_v2
#SBATCH --output=reports/fastseqprop_gumbel_v2/slurm_%A_%a.out
#SBATCH --error=reports/fastseqprop_gumbel_v2/slurm_%A_%a.err
#SBATCH --time=00:30:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --array=0-3
#SBATCH --requeue

# ============================================================
# Gumbel-softmax v2 — Literature-Informed Hyperparameters
# ============================================================
# Key changes from v1 (all per Ledidi Schreiber 2025):
#   - No temperature annealing (fixed tau=1.0)
#   - Higher LR range (0.01 to 1.0)
#
# Config 0: STE control       (LR=0.1, anneal=0.999)
# Config 1: Gumbel Ledidi     (LR=1.0, anneal=1.0)
# Config 2: Gumbel mid LR     (LR=0.1, anneal=1.0)
# Config 3: Gumbel low LR     (LR=0.01, anneal=1.0)
#
# All: seed=42, 1000 iterations, log_gap, patience=100
#
# Resource sizing (from the gumbel v1 run):
#   Memory: peak 3.0G -> 4G
#   Walltime: max 14 min -> 30 min
#   CPU: 2 cores sufficient
# ============================================================

set -euo pipefail

MAX_RETRIES=2

echo "=============================================="
echo "Gumbel-Softmax v2 Test"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Array Task ID: $SLURM_ARRAY_TASK_ID"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "=============================================="
echo ""

PROJECT_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Create output directories
mkdir -p "$PROJECT_DIR/reports/fastseqprop_gumbel_v2"
mkdir -p "$PROJECT_DIR/results/fastseqprop_gumbel_v2/config_${SLURM_ARRAY_TASK_ID}"

# --- Genomepy cache isolation (one per array task to avoid corruption) ---
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

# Pre-cleanup to avoid corruption from shared home
rm -rf ~/.local/share/genomepy || true
rm -rf ~/.cache/genomepy || true

# --- Environment setup ---
source /etc/profile.d/modules.sh
module load anaconda
module load data.science
eval "$(conda shell.bash hook)"
conda activate gReLu

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

echo "Environment check:"
python --version
nvidia-smi --query-gpu=name,memory.total --format=csv
echo ""

cd "$PROJECT_DIR"

# --- Run single task with retry logic ---
for attempt in $(seq 1 $MAX_RETRIES); do
    echo ">>> Attempt $attempt of $MAX_RETRIES"
    exit_code=0
    python scripts/run-ISM/fastseqprop_sweep/run_gumbel_v2_test.py --config-id "$SLURM_ARRAY_TASK_ID" || exit_code=$?

    if [ $exit_code -eq 0 ]; then
        break
    fi

    echo "WARNING: Attempt $attempt failed with exit code $exit_code"
    if [ $attempt -lt $MAX_RETRIES ]; then
        echo "Retrying in 10 seconds..."
        sleep 10
    fi
done

echo ""
echo "=============================================="
echo "Config $SLURM_ARRAY_TASK_ID completed with exit code: $exit_code (attempt $attempt/$MAX_RETRIES)"
echo "End Time: $(date)"
echo "=============================================="

exit $exit_code
