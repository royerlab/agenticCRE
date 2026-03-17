#!/bin/bash
#SBATCH --job-name=e2e_agent_ux
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=32G
#SBATCH --time=4:00:00
#SBATCH --cpus-per-task=4
#SBATCH --output=logs/e2e_agent_ux_%j.out
#SBATCH --error=logs/e2e_agent_ux_%j.err
#
# E2E test: AgenticCREAgent with design plan confirmation + logging
#
# Submits from the agent-ux worktree:
#   cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-agent-ux
#   sbatch scripts/e2e-tests/run_agent_ux_e2e.sh
#
# Monitor:
#   tail -f logs/e2e_agent_ux_*.out

set -euo pipefail

# --- Detect repo root ---
# SLURM_SUBMIT_DIR is the directory where sbatch was invoked.
# BASH_SOURCE[0] is unreliable because SLURM copies the script to /var/spool.
REPO_ROOT="${SLURM_SUBMIT_DIR}"
echo "Repo root: ${REPO_ROOT}"
echo "Job ID: ${SLURM_JOB_ID}"
echo "Node: $(hostname)"
echo "Date: $(date)"
echo

# --- Create logs directory (SBATCH --output references it) ---
mkdir -p "${REPO_ROOT}/logs"

# --- Environment setup ---
module purge
module load anaconda/25.3.1
module load cuda/12.1
conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu

# Install package in editable mode (worktree may not have it)
pip install -e "${REPO_ROOT}" --quiet 2>/dev/null || true

# Clear CLAUDECODE so the SDK can spawn its own CLI subprocess
unset CLAUDECODE

# Run GPU tools directly (we already have a GPU on this node).
# Without this, the MCP server tries to submit inner SLURM jobs whose
# input/output files land on node-local /tmp — inaccessible from other nodes.
export AGENTICCRE_EXECUTION_MODE=direct

echo "Python: $(which python)"
echo "PyTorch CUDA: $(python -c 'import torch; print(torch.cuda.is_available())')"
echo "GPU: $(python -c 'import torch; print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none")')"
echo

# --- Run E2E test ---
python "${REPO_ROOT}/scripts/e2e-tests/e2e_agent_ux.py"
EXIT_CODE=$?

echo
echo "========================================"
echo "SLURM job ${SLURM_JOB_ID} finished with exit code ${EXIT_CODE}"
echo "========================================"

# List session output files
echo
echo "Session files:"
ls -la "${REPO_ROOT}/results/e2e_agent_ux/session_"* 2>/dev/null || echo "  (no session dirs)"
echo
echo "Log files:"
echo "  stdout: logs/e2e_agent_ux_${SLURM_JOB_ID}.out"
echo "  stderr: logs/e2e_agent_ux_${SLURM_JOB_ID}.err"

exit ${EXIT_CODE}
