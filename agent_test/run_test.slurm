#!/bin/bash
#SBATCH --job-name=test_sdk_agent
#SBATCH --output=slurm_logs/slurm_%j.out
#SBATCH --error=slurm_logs/slurm_%j.err
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=256G
#SBATCH --time=8:00:00

# Load modules
module load anaconda
source activate gReLu

# Set checkpoint dir
export DECIMA_CHECKPOINT_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Run test with unbuffered output
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/agent_test
export PYTHONUNBUFFERED=1

# =============================================================================
# Choose which test to run:
# =============================================================================
# test_sdk_predict.py  - Quick analysis test (~1-2 min) - tests tool calling
# test_sdk_design.py   - Design test (~10-30 min) - tests sequence optimization
# test_sdk_agent.py    - Full design test (longer) - original test
# =============================================================================

# Default: run the design test with limited iterations
python -u test_sdk_design.py
