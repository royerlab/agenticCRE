#!/bin/bash
#SBATCH --job-name=ledidi_diag
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=02:00:00
#SBATCH --exclude=gpu-i-1
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-zero-edits/results/ledidi_fix/slurm_%j.out

set -euo pipefail
WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-zero-edits
cd "$WT"
source ./scripts/activate_grelu.sh
./scripts/assert_agenticcre_tree.sh

export DECIMA_CHECKPOINT_DIR=/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
export DECIMA_SRC_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/DanioDecima/daniodecima-main/src/decima
export AGENTICCRE_EXECUTION_MODE=direct
export PROBE_OUT="$WT/results/ledidi_fix/diagnose_${SLURM_JOB_ID}.json"
export PROBE_ITERS=200

echo "checkpoint: $DECIMA_CHECKPOINT_DIR"
echo "git HEAD:   $(git rev-parse HEAD)"
nvidia-smi --query-gpu=name,memory.total --format=csv

python -u scripts/ledidi_fix/diagnose.py
