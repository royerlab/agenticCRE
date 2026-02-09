#!/bin/bash
#SBATCH --job-name=agenticcre-e2e
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=4:00:00
#SBATCH --output=logs/e2e_test_%j.out
#SBATCH --error=logs/e2e_test_%j.err

# AgenticCRE E2E Test Runner
#
# This script runs end-to-end tests on a GPU node via SLURM.
#
# Usage:
#   sbatch tests/run_e2e_slurm.sh
#
# Optional arguments (via environment variables):
#   TEST_SUBSET: Run specific test file (e.g., "test_muscle_enhancer.py")
#   PYTEST_ARGS: Additional pytest arguments
#
# Example:
#   TEST_SUBSET=test_muscle_enhancer.py sbatch tests/run_e2e_slurm.sh
#   PYTEST_ARGS="-k design_myotome" sbatch tests/run_e2e_slurm.sh

set -e  # Exit on error

# Get the script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "========================================"
echo "AgenticCRE E2E Test Runner"
echo "========================================"
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURMD_NODENAME"
echo "GPUs: $CUDA_VISIBLE_DEVICES"
echo "Date: $(date)"
echo "Project root: $PROJECT_ROOT"
echo "========================================"

# Create logs directory if it doesn't exist
mkdir -p "$PROJECT_ROOT/logs"

# Load required modules
echo "Loading modules..."
module load anaconda
module load data.science

# Activate conda environment
echo "Activating gReLu environment..."
conda activate gReLu

# Verify GPU access
echo "Checking GPU availability..."
python -c "import torch; print(f'PyTorch version: {torch.__version__}'); print(f'CUDA available: {torch.cuda.is_available()}'); print(f'GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"None\"}')"

# Check for API key
if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "Warning: ANTHROPIC_API_KEY not set. E2E tests will be skipped."
fi

# Change to project root
cd "$PROJECT_ROOT"

# Install package in development mode (if needed)
echo "Ensuring package is installed..."
pip install -e . --quiet

# Determine which tests to run
TEST_PATH="tests/e2e"
if [ -n "$TEST_SUBSET" ]; then
    TEST_PATH="tests/e2e/$TEST_SUBSET"
fi

# Run tests
echo ""
echo "Running E2E tests..."
echo "Test path: $TEST_PATH"
echo "========================================"

# Set test mode to FULL for E2E tests
export TEST_MODE=full

# Run pytest with verbose output
pytest "$TEST_PATH" \
    -v \
    -s \
    --tb=long \
    --capture=no \
    $PYTEST_ARGS \
    2>&1 | tee "logs/e2e_test_${SLURM_JOB_ID}_output.log"

TEST_EXIT_CODE=${PIPESTATUS[0]}

echo ""
echo "========================================"
echo "Test completed with exit code: $TEST_EXIT_CODE"
echo "Log file: logs/e2e_test_${SLURM_JOB_ID}_output.log"
echo "========================================"

exit $TEST_EXIT_CODE
