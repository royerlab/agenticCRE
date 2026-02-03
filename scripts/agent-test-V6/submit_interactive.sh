#!/bin/bash
# =============================================================================
# AgenticCRE V6 Test - Interactive Compute Node Submission
# =============================================================================
#
# This script requests an interactive compute node and runs the agent test.
#
# Resources requested:
#   - 64GB memory
#   - 4 CPUs
#   - 1 GPU
#   - 4 hour time limit
#
# SLURM logs are saved to results/agent-test-V6/
#
# Usage:
#   ./scripts/agent-test-V6/submit_interactive.sh
#
# Prerequisites:
#   - ANTHROPIC_API_KEY environment variable must be set
#   - conda environment 'gReLu' must exist
#
# =============================================================================

set -e

# Get repository root
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RESULTS_DIR="${REPO_ROOT}/results/agent-test-V6"

echo "=============================================="
echo "AgenticCRE V6 Test - Interactive Submission"
echo "=============================================="
echo "Repository root: ${REPO_ROOT}"
echo "Results directory: ${RESULTS_DIR}"
echo ""

# Create results directory
mkdir -p "${RESULTS_DIR}"

# Check for API key
if [ -z "${ANTHROPIC_API_KEY}" ]; then
    echo "ERROR: ANTHROPIC_API_KEY environment variable is not set"
    echo "Please set it with: export ANTHROPIC_API_KEY=your_key"
    exit 1
fi

echo "ANTHROPIC_API_KEY is set (length: ${#ANTHROPIC_API_KEY} chars)"
echo ""

# DanioDecima checkpoint path
DECIMA_CHECKPOINT="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

echo "Submitting interactive job with:"
echo "  Memory: 64GB"
echo "  CPUs: 4"
echo "  GPUs: 1"
echo "  Time limit: 4 hours"
echo ""
echo "SLURM logs will be saved to:"
echo "  stdout: ${RESULTS_DIR}/slurm_<jobid>.out"
echo "  stderr: ${RESULTS_DIR}/slurm_<jobid>.err"
echo ""
echo "Starting interactive session..."
echo ""

# Submit interactive job
srun \
    --job-name=agenticcre_v6 \
    --gres=gpu:1 \
    --mem=64G \
    --cpus-per-task=4 \
    --time=4:00:00 \
    --output="${RESULTS_DIR}/slurm_%j.out" \
    --error="${RESULTS_DIR}/slurm_%j.err" \
    --pty bash -c "
        echo '=============================================='
        echo 'Interactive node allocated'
        echo '=============================================='
        echo 'Hostname: '\$(hostname)
        echo 'SLURM Job ID: '\${SLURM_JOB_ID}
        echo ''

        # Load required modules
        echo 'Loading modules...'
        module load anaconda
        module load data.science

        # Activate conda environment
        echo 'Activating conda environment: gReLu'
        source \$(conda info --base)/etc/profile.d/conda.sh
        conda activate gReLu

        # Set environment variables
        export DECIMA_CHECKPOINT_DIR='${DECIMA_CHECKPOINT}'
        export ANTHROPIC_API_KEY='${ANTHROPIC_API_KEY}'

        echo ''
        echo 'Environment:'
        echo '  Python: '\$(which python)
        echo '  DECIMA_CHECKPOINT_DIR: '\${DECIMA_CHECKPOINT_DIR}
        echo '  ANTHROPIC_API_KEY: set (length: '\${#ANTHROPIC_API_KEY}' chars)'
        echo ''

        # Check GPU
        echo 'GPU check:'
        nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
        echo ''

        # Run the agent test
        echo '=============================================='
        echo 'Starting AgenticCRE V6 Test'
        echo '=============================================='
        python '${REPO_ROOT}/scripts/agent-test-V6/run_agent_test_v6.py'

        echo ''
        echo '=============================================='
        echo 'Agent test completed'
        echo '=============================================='
        echo 'Results saved to: ${RESULTS_DIR}'
    "

echo ""
echo "=============================================="
echo "Interactive session ended"
echo "=============================================="
