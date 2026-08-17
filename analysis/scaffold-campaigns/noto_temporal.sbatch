#!/bin/bash
#SBATCH --job-name=noto_temporal
#SBATCH --partition=gpu
#SBATCH --gpus=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=48G
#SBATCH --time=00:40:00
#SBATCH --exclude=gpu-i-1
#SBATCH --output=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/campaigns_scaffold/temporal/noto_temporal_%j.out
#SBATCH --error=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/campaigns_scaffold/temporal/noto_temporal_%j.out

set -euo pipefail
REPO=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
T=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/campaigns_scaffold/temporal

source "$REPO/scripts/activate_grelu.sh"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export OUT_JSON="$T/noto_temporal_daniocell.json"
export OUT_CSV="$T/noto_temporal_daniocell.csv"

echo "host=$(hostname) job=$SLURM_JOB_ID $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null|head -1)"
python "$T/noto_temporal_daniocell.py"
echo "DONE rc=$?"
