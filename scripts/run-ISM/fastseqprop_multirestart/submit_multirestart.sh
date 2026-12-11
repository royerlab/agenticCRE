#!/bin/bash
#SBATCH --job-name=fsp_restart
#SBATCH --output=reports/fastseqprop_multirestart/slurm_%A_%a.out
#SBATCH --error=reports/fastseqprop_multirestart/slurm_%A_%a.err
#SBATCH --time=00:30:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --array=0-47
#SBATCH --requeue

# ============================================================
# FastSeqProp Multi-Restart (48 configs)
# ============================================================
# 3 HP groups x 16 seeds = 48 runs
#   fast_explore (0-15):  lr=0.1,  anneal=0.999
#   moderate     (16-31): lr=0.05, anneal=0.999
#   no_anneal    (32-47): lr=0.05, anneal=1.0
#
# Target: adaxial cell @ 16hpf, log_gap objective, 1000 iterations
#
# Resource sizing (from HP sweep job 28086463):
#   Memory: peak 2.5G -> 4G requested
#   Walltime: max 14 min -> 30 min requested
#   CPU: 24% eff with 4 cores -> 2 cores
# ============================================================

set -euo pipefail

MAX_RETRIES=2

echo "=============================================="
echo "FastSeqProp Multi-Restart"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Array Task ID: $SLURM_ARRAY_TASK_ID"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "=============================================="
echo ""

PROJECT_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Create output directories
mkdir -p "$PROJECT_DIR/reports/fastseqprop_multirestart"
mkdir -p "$PROJECT_DIR/results/fastseqprop_multirestart/config_$(printf '%02d' $SLURM_ARRAY_TASK_ID)"

# --- Genomepy cache isolation ---
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

# Pre-cleanup (tolerate NFS lock files)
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

# --- Run with retry ---
for attempt in $(seq 1 $MAX_RETRIES); do
    echo ">>> Attempt $attempt of $MAX_RETRIES"
    exit_code=0
    python scripts/run-ISM/fastseqprop_multirestart/run_restart_task.py --config-id "$SLURM_ARRAY_TASK_ID" || exit_code=$?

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
