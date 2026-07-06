#!/bin/bash
#SBATCH --job-name=noto-offtarget-audit
#SBATCH --partition=gpu
#SBATCH --gpus=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#SBATCH --exclude=gpu-i-1
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design/logs/offtarget_audit_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design/logs/offtarget_audit_%j.err
#
# Comp-biologist Q3 off-target audit (50%-of-target rule) on the pIGLET14a winners.
# Fast: 2 forward passes in DIRECT mode. `|| true` so a benign teardown SIGBUS
# (see docs/lessons/agentic-headless-run-gotchas.md #2) doesn't mark it FAILED.

set -o pipefail
WORKTREE=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design
cd "$WORKTREE"
echo "[setup] job ${SLURM_JOB_ID:-?} on ${SLURMD_NODENAME:-$(hostname)} at $(date)"
source scripts/activate_grelu.sh
export AGENTICCRE_EXECUTION_MODE=direct
export AGENTICCRE_AUDIT_OUT="/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf_multisite/direct_34658342/offtarget_audit"
python -c "import agenticcre; print('[setup] agenticcre from', agenticcre.__file__)"
PYTHONUNBUFFERED=1 python run_offtarget_audit.py || true
echo "[done] $(date)"
