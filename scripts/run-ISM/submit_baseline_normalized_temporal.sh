#!/bin/bash
#SBATCH --job-name=dc_baseline_norm
#SBATCH --output=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/logs/baseline_norm_%A_%a.out
#SBATCH --error=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/logs/baseline_norm_%A_%a.err
#SBATCH --time=08:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --constraint="h100|h200"
#SBATCH --array=0-2

# ============================================================
# Baseline-normalized temporal log-gap objective (Approach 1)
# ============================================================
# 3 temporal profiles, λ=0.3 (stronger than raw temporal_log_gap
# because we're penalizing fold-change, not raw expression):
#   0: early peak  (14-21 hpf) — expression peaks early, decreases over time
#   1: mid peak    (48-58 hpf) — expression peaks at mid-development
#   2: late peak   (72-82 hpf) — expression peaks late
# ============================================================

TIMEPOINTS=("14-21" "48-58" "72-82")
TP=${TIMEPOINTS[$SLURM_ARRAY_TASK_ID]}
LAMBDA=0.3

RESULTS_BASE=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell
PROJECT_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell
OUT_DIR=${RESULTS_BASE}/baseline_normalized/tp_${TP}_lambda_${LAMBDA}

echo "=== Baseline-Normalized Temporal: MHB@${TP} lambda=${LAMBDA} | Job ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID} | $(date) ==="

mkdir -p $OUT_DIR

source /etc/profile.d/modules.sh
module load anaconda
module load data.science
eval "$(conda shell.bash hook)"
conda activate gReLu

# Fix libstdc++ conflict: ensure conda's lib is first on LD_LIBRARY_PATH
export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:$(echo $LD_LIBRARY_PATH | tr ':' '\n' | grep -v '/hpc/apps/r/' | tr '\n' ':')

nvidia-smi --query-gpu=name,memory.total --format=csv

export BASELINE_MHB_PATH="${RESULTS_BASE}/baseline_mhb_temporal.json"

python scripts/run-ISM/run_daniocell_seed_exploration.py \
    --seed 42 \
    --target_celltype "midbrain-hindbrain boundary" \
    --timepoint "$TP" \
    --output_dir $OUT_DIR \
    --rounds 100 \
    --objective "baseline_temporal_log_gap" \
    --epsilon 0.1 \
    --lambda_temporal $LAMBDA \
    --label "baseline_norm_tp${TP}_lambda${LAMBDA}"

echo "=== Done exit=$? | $(date) ==="
