#!/bin/bash
#SBATCH --job-name=eye_SDK_v5_agent
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/eye_enhancer_24hpf_SDK_v5/slurm_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/eye_enhancer_24hpf_SDK_v5/slurm_%j.err
#SBATCH --time=06:00:00  # NOTE: 6 hours needed for true agent (may run multiple optimizations)
#SBATCH --mem=64G
#SBATCH --cpus-per-task=4
#SBATCH --gres=gpu:1
#SBATCH --partition=gpu

# ==============================================
# Agentic Eye Enhancer Design (SDK v5)
# ==============================================
# VERSION 5: TRUE AGENTIC BEHAVIOR
#
# Key difference from v1-v4:
#   - MINIMAL prompt (no prescribed steps/tools)
#   - Claude DISCOVERS which tools to use
#   - Claude DECIDES on parameters
#   - Claude ADAPTS based on results
#
# This tests genuine agentic reasoning vs
# just following a scripted workflow.
# ==============================================

echo "=============================================="
echo "Agentic Eye Enhancer Design (SDK v5 - TRUE AGENT)"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Timestamp: $(date)"
echo ""
echo "NOTE: This uses a MINIMAL prompt to test"
echo "      true agentic behavior (autonomous"
echo "      tool discovery and reasoning)."
echo "=============================================="
echo ""

PYTHON=/home/yang-joon.kim/.conda/envs/gReLu/bin/python

echo "Environment check:"
$PYTHON --version
nvidia-smi --query-gpu=name,memory.total --format=csv

source /home/yang-joon.kim/.bashrc 2>/dev/null || true

if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "WARNING: ANTHROPIC_API_KEY not set!"
    exit 1
fi
echo "ANTHROPIC_API_KEY: [set]"

cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

echo ""
echo "Starting TRUE AGENTIC design (v5)..."
echo "Claude will autonomously discover tools and approach."
echo ""

$PYTHON scripts/eye_enhancer_24hpf_SDK_v5/design_eye_enhancer_agentic.py

echo ""
echo "=============================================="
echo "Job Completed: $(date)"
echo "=============================================="
echo ""
echo "Output files:"
ls -la results/eye_enhancer_24hpf_SDK_v5/
