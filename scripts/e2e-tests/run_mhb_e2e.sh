#!/bin/bash
#SBATCH --job-name=agenticcre-mhb
#SBATCH --partition=cpu
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=10:00:00
#SBATCH --output=logs/mhb_e2e_%j.out
#SBATCH --error=logs/mhb_e2e_%j.err

# MHB enhancer design E2E — parallel seed architecture
#
# This coordinator job runs the agent reasoning on a CPU node.
# Each ISM seed is submitted as a separate GPU SLURM job (in parallel)
# via AGENTICCRE_EXECUTION_MODE=slurm.
#
# Timeline: coordinator waits ~2h for the slowest seed (100 iterations).
# The 3 seeds run simultaneously so total GPU wall time ≈ max(seed wall times).
#
# Submit from worktree root:
#   cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-test-agent
#   mkdir -p logs
#   sbatch scripts/e2e-tests/run_mhb_e2e.sh

set -euo pipefail

REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-test-agent"
echo "[setup] Repo root: $REPO_ROOT"
echo "[setup] Job ID:    $SLURM_JOB_ID"
echo "[setup] Node:      $SLURMD_NODENAME"
echo "[setup] Time:      $(date)"

# Environment
module load anaconda
module load data.science
conda activate gReLu

# Ensure worktree install is current (editable install from this worktree)
pip install -e "$REPO_ROOT" -q

# Clear CLAUDECODE to prevent nested-session crash
unset CLAUDECODE
echo "[setup] CLAUDECODE cleared"
echo "[setup] ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:+set (${#ANTHROPIC_API_KEY} chars)}"

# Force SLURM execution mode: coordinator is a SLURM job (SLURM_JOB_ID is set),
# which would normally trigger AUTO→COMPUTE→direct execution (no GPU!).
# SLURM mode overrides this so ISM seeds are submitted as GPU SLURM jobs.
export AGENTICCRE_EXECUTION_MODE=slurm
echo "[setup] AGENTICCRE_EXECUTION_MODE=$AGENTICCRE_EXECUTION_MODE"

# Shared NFS path for SLURM job I/O (input.json, output.json).
# Required because /tmp is node-local: GPU seed jobs on other nodes can't
# read input files written to /tmp on the coordinator node.
export AGENTICCRE_SLURM_OUTPUT_DIR="$REPO_ROOT/logs/slurm_jobs"
mkdir -p "$AGENTICCRE_SLURM_OUTPUT_DIR"
echo "[setup] AGENTICCRE_SLURM_OUTPUT_DIR=$AGENTICCRE_SLURM_OUTPUT_DIR"

# Create log dirs on shared FS
mkdir -p "$REPO_ROOT/logs/agent_sessions"

echo ""
echo "========================================"
echo "Starting MHB Enhancer Design (E2E)"
echo "Parallel seed architecture:"
echo "  - This job: agent reasoning (CPU)"
echo "  - Child jobs: 3x ISM seeds (GPU, parallel)"
echo "========================================"
echo ""

PYTHONUNBUFFERED=1 python "$REPO_ROOT/scripts/e2e-tests/mhb_design_agent.py"

echo ""
echo "[done] $(date)"
