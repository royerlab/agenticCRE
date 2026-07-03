#!/bin/bash
#SBATCH --job-name=noto-multisite-ism
#SBATCH --partition=gpu
#SBATCH --gpus=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=6:00:00
#SBATCH --array=0-3
#SBATCH --exclude=gpu-i-1
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design/logs/multisite_ism_%A_%a.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design/logs/multisite_ism_%A_%a.err
#
# Deterministic cross-locus notochord ISM: 4 parallel GPU tasks
# (ihhb, col2a1b) × (pIGLET14a, pIGLET24b), each a min_gap ISM in DIRECT mode
# (model in-process on the task's own GPU — no child SLURM submission).
# Replaces the agentic run 34657646 that no-op'd.
#
#   cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design
#   sbatch submit_multisite_ism_array.sh

set -eo pipefail

WORKTREE=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design
cd "$WORKTREE"
echo "[setup] array ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID} on ${SLURMD_NODENAME:-$(hostname)} at $(date)"

source scripts/activate_grelu.sh

# In-process model on THIS GPU node (each task = 1 GPU, 1 combo) — NOT slurm routing.
export AGENTICCRE_EXECUTION_MODE=direct
export AGENTICCRE_MULTISITE_OUT="/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf_multisite/direct_${SLURM_ARRAY_JOB_ID}"
mkdir -p "$AGENTICCRE_MULTISITE_OUT"

echo "[setup] OUT=$AGENTICCRE_MULTISITE_OUT  task=$SLURM_ARRAY_TASK_ID"
python -c "import agenticcre; print('[setup] agenticcre from', agenticcre.__file__)"

PYTHONUNBUFFERED=1 python run_one_ism.py

echo "[done] task $SLURM_ARRAY_TASK_ID at $(date)"
