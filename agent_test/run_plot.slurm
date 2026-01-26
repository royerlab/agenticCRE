#!/bin/bash
#SBATCH --job-name=plot_trajectory
#SBATCH --output=slurm_logs/slurm_%j.out
#SBATCH --error=slurm_logs/slurm_%j.err
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=2:00:00

# Load modules
module load anaconda
source activate gReLu

# Set checkpoint dir
export DECIMA_CHECKPOINT_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Run with unbuffered output
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/agent_test
export PYTHONUNBUFFERED=1

python -u plot_optimization_trajectory.py
