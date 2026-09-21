#!/bin/bash
#SBATCH --job-name=agenticcre_v6
#SBATCH --partition=preempted
#SBATCH --gres=gpu:a40:1
#SBATCH --mem=64G
#SBATCH --cpus-per-task=4
#SBATCH --time=18:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/agent-test-V6/slurm_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/agent-test-V6/slurm_%j.err

# =============================================================================
# AgenticCRE V6 Test - Batch Submission
# =============================================================================

set -e

# Repository root - hardcoded for sbatch context
# SLURM_SUBMIT_DIR is the directory from which sbatch was called
REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
cd "${REPO_ROOT}"

echo "=============================================="
echo "AgenticCRE V6 Test - Batch Execution"
echo "=============================================="
echo "Hostname: $(hostname)"
echo "SLURM Job ID: ${SLURM_JOB_ID}"
echo "Repository root: ${REPO_ROOT}"
echo ""

# Load required modules
echo "Loading modules..."
module load anaconda
module load data.science

# Activate conda environment
echo "Activating conda environment: gReLu"
source $(conda info --base)/etc/profile.d/conda.sh
conda activate gReLu

# Set environment variables
export DECIMA_CHECKPOINT_DIR="/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Use custom genomepy cache to avoid corruption from concurrent cluster jobs
export XDG_CACHE_HOME="/hpc/mydata/yang-joon.kim/cache"
export GENOMEPY_CACHE_DIR="/hpc/mydata/yang-joon.kim/cache/genomepy/agent_test_v6"

echo ""
echo "Environment:"
echo "  Python: $(which python)"
echo "  DECIMA_CHECKPOINT_DIR: ${DECIMA_CHECKPOINT_DIR}"
echo "  XDG_CACHE_HOME: ${XDG_CACHE_HOME}"
echo "  GENOMEPY_CACHE_DIR: ${GENOMEPY_CACHE_DIR}"
echo "  ANTHROPIC_API_KEY: set (length: ${#ANTHROPIC_API_KEY} chars)"
echo ""

# Check GPU
echo "GPU check:"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
echo ""

# Run the agent test
echo "=============================================="
echo "Starting AgenticCRE V6 Test"
echo "=============================================="
python "${REPO_ROOT}/scripts/agent-test-V6/run_agent_test_v6.py"

echo ""
echo "=============================================="
echo "Agent test completed"
echo "=============================================="
echo "Results saved to: ${REPO_ROOT}/results/agent-test-V6/"
