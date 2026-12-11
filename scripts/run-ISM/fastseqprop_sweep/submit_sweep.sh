#!/bin/bash
#SBATCH --job-name=fsp_sweep
#SBATCH --output=reports/fastseqprop_sweep/slurm_%A_%a.out
#SBATCH --error=reports/fastseqprop_sweep/slurm_%A_%a.err
#SBATCH --time=00:30:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --array=0-27
#SBATCH --requeue

# ============================================================
# FastSeqProp Hyperparameter Sweep (28 configs)
# ============================================================
# Core 4x4 grid:  LR {0.005,0.01,0.05,0.1} x anneal {0.99,0.995,0.999,1.0}
# Entropy overlay: ent {0.1,0.5} for slow-annealing combos
# Logit norm off:  4 configs with normalization disabled
#
# Target: adaxial cell @ 16hpf, log_gap objective, 1000 iterations
#
# Resource sizing (from a 28-task sweep run):
#   Memory: peak 2.5G / requested 8G -> reduced to 4G
#   Walltime: max 14 min / requested 1h -> reduced to 30 min
#   CPU: 24% efficiency with 4 cores -> reduced to 2 cores
# ============================================================

set -euo pipefail

MAX_RETRIES=2

echo "=============================================="
echo "FastSeqProp Hyperparameter Sweep"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Array Task ID: $SLURM_ARRAY_TASK_ID"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "=============================================="
echo ""

PROJECT_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Create output directories
mkdir -p "$PROJECT_DIR/reports/fastseqprop_sweep"
mkdir -p "$PROJECT_DIR/results/fastseqprop_sweep/config_$(printf '%02d' $SLURM_ARRAY_TASK_ID)"

# --- Genomepy cache isolation (one per array task to avoid corruption) ---
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

# Pre-cleanup to avoid corruption from shared home
# Use || true because NFS .nfs lock files may be held by concurrent tasks on same node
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

# --- Run single sweep task with retry logic ---
for attempt in $(seq 1 $MAX_RETRIES); do
    echo ">>> Attempt $attempt of $MAX_RETRIES"
    exit_code=0
    python scripts/run-ISM/fastseqprop_sweep/run_sweep_task.py --config-id "$SLURM_ARRAY_TASK_ID" || exit_code=$?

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
