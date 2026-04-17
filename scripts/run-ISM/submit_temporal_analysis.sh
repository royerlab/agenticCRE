#!/bin/bash
#SBATCH --job-name=dc_temporal_analysis
#SBATCH --output=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/logs/temporal_analysis_%j.out
#SBATCH --error=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/logs/temporal_analysis_%j.err
#SBATCH --time=01:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --constraint="h100|h200"

# Temporal expression profile analysis — 4 forward passes + plotting

PROJECT_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell

echo "=== Temporal Expression Analysis | Job $SLURM_JOB_ID | $(date) ==="

source /etc/profile.d/modules.sh
module load anaconda
module load data.science
eval "$(conda shell.bash hook)"
conda activate gReLu

nvidia-smi --query-gpu=name,memory.total --format=csv

cd $PROJECT_DIR
python scripts/run-ISM/analyze_temporal_profiles.py

echo "=== Done exit=$? | $(date) ==="
