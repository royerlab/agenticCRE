#!/bin/bash
#SBATCH --job-name=bench_sim
#SBATCH --output=reports/benchmark_similarity/slurm_%A_%a.out
#SBATCH --error=reports/benchmark_similarity/slurm_%A_%a.err
#SBATCH --time=08:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --array=0-19

# ============================================================
# Benchmark: Similarity-Weighted vs Simple Objective
# ============================================================
# 20 jobs total: 5 celltypes x 4 settings
#
# Celltypes:
#   0-3:  midbrain hindbrain boundary (low specificity)
#   4-7:  notochord (low specificity)
#   8-11: head mesenchyme (medium specificity)
#   12-15: otic placode (medium specificity)
#   16-19: myotome (high specificity, control)
#
# Settings per celltype:
#   A (idx%4=0): simple objective (baseline)
#   B (idx%4=1): similarity_weighted, power=1.0, lambda=1.0
#   C (idx%4=2): similarity_weighted, power=2.0, lambda=1.0
#   D (idx%4=3): similarity_weighted, power=2.0, lambda=1.5
# ============================================================

echo "=============================================="
echo "Benchmark: Similarity-Weighted Objective"
echo "=============================================="
echo "Job Array ID: $SLURM_ARRAY_JOB_ID"
echo "Task ID: $SLURM_ARRAY_TASK_ID"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "=============================================="
echo ""

# Project directory
PROJECT_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-obj-functions

# Create reports directory
mkdir -p $PROJECT_DIR/reports/benchmark_similarity

# Use direct python path (avoid conda activation issues in SLURM)
PYTHON=/home/yang-joon.kim/.conda/envs/gReLu/bin/python

echo "Environment check:"
$PYTHON --version
nvidia-smi --query-gpu=name,memory.total --format=csv
echo ""

# Create results directory
mkdir -p $PROJECT_DIR/results/benchmark_similarity

# Run benchmark for this array index
cd $PROJECT_DIR

$PYTHON scripts/run-ISM/benchmark_similarity_weighted.py \
    --array-index $SLURM_ARRAY_TASK_ID

exit_code=$?

echo ""
echo "=============================================="
echo "Job completed with exit code: $exit_code"
echo "End Time: $(date)"
echo "=============================================="

exit $exit_code
