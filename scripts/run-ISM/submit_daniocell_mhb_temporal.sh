#!/bin/bash
#SBATCH --job-name=dc_mhb_temporal
#SBATCH --output=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/logs/mhb_temporal_%A_%a.out
#SBATCH --error=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/logs/mhb_temporal_%A_%a.err
#SBATCH --time=08:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --constraint="h100|h200"
#SBATCH --array=0-3

# DanioCell MHB temporal experiment — same seed (42) at 4 developmental stages

TIMEPOINTS=("14-21" "24-34" "48-58" "72-82")
TP=${TIMEPOINTS[$SLURM_ARRAY_TASK_ID]}

RESULTS_BASE=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell
PROJECT_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell

echo "=== DanioCell MHB temporal tp=$TP | Job ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID} | $(date) ==="

mkdir -p ${RESULTS_BASE}/mhb_temporal/tp_${TP}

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
    --output_dir ${RESULTS_BASE}/mhb_temporal/tp_${TP} \
    --rounds 100

echo "=== Done exit=$? | $(date) ==="
