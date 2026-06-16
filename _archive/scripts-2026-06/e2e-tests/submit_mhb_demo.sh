#!/bin/bash
#SBATCH --job-name=mhb-demo
#SBATCH --partition=cpu
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=12:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-mhb-agent-demo/logs/mhb_demo_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-mhb-agent-demo/logs/mhb_demo_%j.err
#
# CPU COORDINATOR for the MHB@16hpf production demo.
#
# Runs the agent reasoning (orchestrator + biologist + ml-scientist + comp-biologist)
# on a CPU node. Every GPU tool call — the biologist pre-screen predict_activity,
# the 6-job same-seed multi-objective ISM sweep (decima_optimize_seeds), and the
# comp-biologist uniform re-score — is submitted as its OWN GPU SLURM child job via
# AGENTICCRE_EXECUTION_MODE=slurm. The 6 ISM jobs run in parallel (one GPU each),
# which is why we do NOT use a single GPU node + direct mode (that would run the 6
# ISM threads concurrently on one GPU and OOM at 6x DanioDecima ~31-40GB).
#
# Child GPU jobs import THIS worktree's code (target_only objective, per-seed
# objective_mode, pareto_rank) because slurm_tool_runner.sh prepends
# $AGENTICCRE_REPO_ROOT/src to PYTHONPATH. We set AGENTICCRE_REPO_ROOT below AND
# source activate_grelu.sh (PYTHONPATH shadow) — belt and suspenders.
#
# Submit from the worktree root:
#   cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-mhb-agent-demo
#   mkdir -p logs
#   sbatch scripts/e2e-tests/submit_mhb_demo.sh

set -eo pipefail

WORKTREE=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-mhb-agent-demo
cd "$WORKTREE"
echo "[setup] job ${SLURM_JOB_ID:-?} on ${SLURMD_NODENAME:-$(hostname)} at $(date)"

# module + conda gReLu + LD_LIBRARY_PATH + PYTHONPATH shadow (this worktree) + unset CLAUDECODE
source scripts/activate_grelu.sh

# Child GPU jobs resolve agenticcre from THIS worktree (slurm_tool_runner.sh reads this).
export AGENTICCRE_REPO_ROOT="$WORKTREE"
# Coordinator is itself a SLURM job (SLURM_JOB_ID set) → AUTO would route GPU tools
# to direct (no GPU on this CPU node). Force slurm so GPU tools submit child GPU jobs.
export AGENTICCRE_EXECUTION_MODE=slurm
# Durable outputs root (shared NFS). The launcher itself sets AGENTICCRE_SLURM_OUTPUT_DIR
# to <run_dir>/ism_csv and log_dir to <run_dir>.
export AGENTICCRE_MHB_RESULTS_ROOT="${AGENTICCRE_MHB_RESULTS_ROOT:-/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results}"

echo "[setup] REPO_ROOT=$AGENTICCRE_REPO_ROOT"
echo "[setup] EXECUTION_MODE=$AGENTICCRE_EXECUTION_MODE"
echo "[setup] RESULTS_ROOT=$AGENTICCRE_MHB_RESULTS_ROOT"
echo "[setup] ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:+set (${#ANTHROPIC_API_KEY} chars)}"
python -c "import agenticcre; print('[setup] agenticcre from', agenticcre.__file__)"

echo ""
echo "================================================================"
echo "MHB@16hpf production demo — coordinator (CPU) + child GPU jobs"
echo "================================================================"

PYTHONUNBUFFERED=1 python scripts/e2e-tests/zebrafish_mhb_16hpf_demo.py \
    --model claude-opus-4-7 --max-turns 150

echo ""
echo "[done] $(date)"
