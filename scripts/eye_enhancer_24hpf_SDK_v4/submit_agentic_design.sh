#!/bin/bash
#SBATCH --job-name=eye_enhancer_SDK_v4
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/eye_enhancer_24hpf_SDK_v4/slurm_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/eye_enhancer_24hpf_SDK_v4/slurm_%j.err
#SBATCH --time=02:00:00
#SBATCH --mem=64G
#SBATCH --cpus-per-task=4
#SBATCH --gres=gpu:1
#SBATCH --partition=gpu

# ==============================================
# Agentic Eye Enhancer Design (SDK v4)
# ==============================================
# VERSION 4: Fixed celltype_col to use "celltype"
#   - "celltype" column has 32 fine-grained types at 24hpf
#   - Includes "optic cup" and "solid lens vesicle"
#   - DE analysis should now find optic cup
# ==============================================

echo "=============================================="
echo "Agentic Eye Enhancer Design (SDK v4)"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Timestamp: $(date)"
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
echo "Starting agentic design (v4 - celltype column fix)..."
echo ""

$PYTHON scripts/eye_enhancer_24hpf_SDK_v4/design_eye_enhancer_agentic.py

echo ""
echo "=============================================="
echo "Job Completed: $(date)"
echo "=============================================="
echo ""
echo "Output files:"
ls -la results/eye_enhancer_24hpf_SDK_v4/
