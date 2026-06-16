#!/bin/bash
#SBATCH --job-name=agenticcre-e2e-t3
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=logs/e2e_test3_%j.out
#SBATCH --error=logs/e2e_test3_%j.err

# E2E Phase 3 — GPU design workflow test
# Tests AgenticCREAgent end-to-end: Claude → MCP → decima_optimize (10 iterations) → DesignResult
#
# Submit from worktree root:
#   cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-test-agent
#   mkdir -p logs
#   sbatch scripts/e2e-tests/run_e2e_test3.sh

set -euo pipefail

REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-test-agent"
echo "[setup] Repo root: $REPO_ROOT"
echo "[setup] Job ID: $SLURM_JOB_ID"
echo "[setup] Node: $SLURMD_NODENAME"
echo "[setup] GPU: $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "[setup] Time: $(date)"

# Environment
module load anaconda
module load data.science
conda activate gReLu

# Ensure worktree install is current
pip install -e "$REPO_ROOT" -q

# Clear CLAUDECODE to prevent nested session crash
unset CLAUDECODE
echo "[setup] CLAUDECODE cleared"
echo "[setup] ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:+set (${#ANTHROPIC_API_KEY} chars)}"

# Verify GPU is visible to PyTorch
python -c "import torch; assert torch.cuda.is_available(), 'No GPU!'; print(f'[setup] GPU OK: {torch.cuda.get_device_name(0)}')"

echo ""
echo "========================================"
echo "Starting E2E Test 3 (design workflow)"
echo "========================================"

PYTHONUNBUFFERED=1 python "$REPO_ROOT/scripts/e2e-tests/demo_sdk_agent.py"

echo ""
echo "[done] $(date)"
