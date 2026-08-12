#!/bin/bash
#SBATCH --job-name=noto-offtarget-profiles
#SBATCH --partition=gpu
#SBATCH --gpus=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:45:00
#SBATCH --exclude=gpu-i-1
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design/logs/offtarget_profiles_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design/logs/offtarget_profiles_%j.err
# 6 designs x re-prediction (3 insertion-site contexts). `|| true` for the benign
# teardown SIGBUS (docs/lessons/agentic-headless-run-gotchas.md #2).
set -o pipefail
WORKTREE=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design
cd "$WORKTREE"
echo "[setup] job ${SLURM_JOB_ID:-?} on ${SLURMD_NODENAME:-$(hostname)} at $(date)"
source scripts/activate_grelu.sh
export AGENTICCRE_EXECUTION_MODE=direct
export AGENTICCRE_PROFILES_OUT="/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf_multisite/direct_34658342"
python -c "import agenticcre; print('[setup] agenticcre from', agenticcre.__file__)"
PYTHONUNBUFFERED=1 python compute_offtarget_profiles.py || true
echo "[done] $(date)"
