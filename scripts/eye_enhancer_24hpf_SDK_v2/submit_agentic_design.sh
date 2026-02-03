#!/bin/bash
#SBATCH --job-name=eye_enhancer_SDK_v2
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/eye_enhancer_24hpf_SDK_v2/slurm_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/eye_enhancer_24hpf_SDK_v2/slurm_%j.err
#SBATCH --time=02:00:00
#SBATCH --mem=64G
#SBATCH --cpus-per-task=4
#SBATCH --gres=gpu:1
#SBATCH --partition=gpu

# ==============================================
# Agentic Eye Enhancer Design (SDK v2)
# ==============================================
# This runs the AgenticCREClient to orchestrate
# eye-specific enhancer design through Claude.
#
# VERSION 2 IMPROVEMENTS:
#   - Fixed de_tools.py atlas path (Zebrahub loads)
#   - Fixed motif_validate_tools.py (optic cup markers)
#   - Enhanced design goal with explicit tool usage
# ==============================================

echo "=============================================="
echo "Agentic Eye Enhancer Design (SDK v2 - Fixed)"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Timestamp: $(date)"
echo "=============================================="
echo ""

# Use full path to Python (gReLu environment)
PYTHON=/home/yang-joon.kim/.conda/envs/gReLu/bin/python

echo "Environment check:"
$PYTHON --version
echo "Python: $PYTHON"
nvidia-smi --query-gpu=name,memory.total --format=csv

# Set ANTHROPIC_API_KEY - load from bashrc
source /home/yang-joon.kim/.bashrc 2>/dev/null || true

# Check API key
if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "WARNING: ANTHROPIC_API_KEY not set!"
    echo "Please set it in your environment or ~/.bashrc"
    exit 1
fi
echo "ANTHROPIC_API_KEY: [set]"

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Create output directory if it doesn't exist
mkdir -p results/eye_enhancer_24hpf_SDK_v2

echo ""
echo "Starting agentic design (v2)..."
echo ""

# Run the agentic design script using full Python path
$PYTHON scripts/eye_enhancer_24hpf_SDK_v2/design_eye_enhancer_agentic.py

echo ""
echo "=============================================="
echo "Job Completed: $(date)"
echo "=============================================="
echo ""
echo "Output files:"
ls -la results/eye_enhancer_24hpf_SDK_v2/
