#!/bin/bash
#SBATCH --job-name=dc_temporal_obj
#SBATCH --output=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/logs/temporal_obj_%A_%a.out
#SBATCH --error=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/logs/temporal_obj_%A_%a.err
#SBATCH --time=08:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --constraint="h100|h200"
#SBATCH --array=0-11

# ============================================================
# Joint cell-type + temporal specificity objective (Experiment B)
# ============================================================
# 3 timepoints × 4 lambda values = 12 jobs
#
# Objective: temporal_log_gap
#   score = log(MHB@target_tp + ε) - log(mean_bg@target_tp + ε)
#          - λ * log(max(MHB@other_tps) + ε)
#
# Array layout:
#   0-3:  MHB @ 14-21 hpf (early)  with λ = 0.1, 0.3, 0.5, 1.0
#   4-7:  MHB @ 48-58 hpf (mid)    with λ = 0.1, 0.3, 0.5, 1.0
#   8-11: MHB @ 72-82 hpf (late)   with λ = 0.1, 0.3, 0.5, 1.0
# ============================================================

TIMEPOINTS=("14-21" "14-21" "14-21" "14-21" "48-58" "48-58" "48-58" "48-58" "72-82" "72-82" "72-82" "72-82")
LAMBDAS=(0.1 0.3 0.5 1.0 0.1 0.3 0.5 1.0 0.1 0.3 0.5 1.0)

TP=${TIMEPOINTS[$SLURM_ARRAY_TASK_ID]}
LAMBDA=${LAMBDAS[$SLURM_ARRAY_TASK_ID]}

RESULTS_BASE=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell
PROJECT_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell
OUT_DIR=${RESULTS_BASE}/temporal_objective/tp_${TP}_lambda_${LAMBDA}

echo "=== Temporal Objective: MHB@${TP} lambda=${LAMBDA} | Job ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID} | $(date) ==="

mkdir -p $OUT_DIR

source /etc/profile.d/modules.sh
module load anaconda
module load data.science
eval "$(conda shell.bash hook)"
conda activate gReLu

nvidia-smi --query-gpu=name,memory.total --format=csv

cd $PROJECT_DIR

python scripts/run-ISM/run_daniocell_seed_exploration.py \
    --seed 42 \
    --target_celltype "midbrain-hindbrain boundary" \
    --timepoint "$TP" \
    --output_dir $OUT_DIR \
    --rounds 100 \
    --objective "temporal_log_gap" \
    --epsilon 0.1 \
    --lambda_temporal $LAMBDA \
    --label "tp${TP}_lambda${LAMBDA}"

echo "=== Done exit=$? | $(date) ==="
