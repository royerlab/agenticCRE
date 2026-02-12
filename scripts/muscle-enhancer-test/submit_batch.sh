#!/bin/bash
#SBATCH --job-name=muscle_enhancer_16hpf
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=256G
#SBATCH --cpus-per-task=4
#SBATCH --time=18:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/muscle-enhancer-test/slurm.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/muscle-enhancer-test/slurm.err

# =============================================================================
# AgenticCRE Test - Muscle-Specific Enhancer at 16hpf
# =============================================================================
#
# Design goal: Muscle-specific enhancer targeting myotome cells at 16hpf
#
# Run with: sbatch scripts/muscle-enhancer-test/submit_batch.sh
# Monitor:  tail -f results/muscle-enhancer-test/slurm_*.out
# =============================================================================

set -e

# Repository root - hardcoded for sbatch context
REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
cd "${REPO_ROOT}"

echo "=============================================="
echo "AgenticCRE - Muscle Enhancer @ 16hpf"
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
export DECIMA_CHECKPOINT_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Use custom genomepy cache to avoid corruption from concurrent cluster jobs
# Each test gets its own subdirectory
export XDG_CACHE_HOME="/hpc/mydata/yang-joon.kim/cache"
export GENOMEPY_CACHE_DIR="/hpc/mydata/yang-joon.kim/cache/genomepy/muscle_enhancer_16hpf"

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
echo "Starting Muscle Enhancer Design @ 16hpf"
echo "=============================================="
python "${REPO_ROOT}/scripts/muscle-enhancer-test/run_muscle_enhancer_test.py"

echo ""
echo "=============================================="
echo "Agent test completed"
echo "=============================================="
echo "Results saved to: ${REPO_ROOT}/results/muscle-enhancer-test/"

# List output files
echo ""
echo "Output files:"
ls -la "${REPO_ROOT}/results/muscle-enhancer-test/"
