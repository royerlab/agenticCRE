#!/bin/bash
#SBATCH --job-name=compare_eye
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus=1
#SBATCH --mem=32G
#SBATCH --time=1:00:00
#SBATCH --output=results/eye_enhancer_24hpf_agentV2/comparison/slurm_%j.out
#SBATCH --error=results/eye_enhancer_24hpf_agentV2/comparison/slurm_%j.err

# Compare Simple vs Similarity-Weighted Eye Enhancer Designs

echo "=============================================="
echo "Compare Simple vs Weighted Eye Enhancers"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Timestamp: $(date)"
echo "=============================================="

# Load modules
module purge
module load anaconda/25.3.1
module load cuda/12.1

# Activate conda environment
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Create output directory
mkdir -p results/eye_enhancer_24hpf_agentV2/comparison

# Set temporary cache directory
export XDG_CACHE_HOME=/tmp/cache_$SLURM_JOB_ID
mkdir -p $XDG_CACHE_HOME

# Show environment info
echo ""
echo "Environment check:"
python --version
which python
echo ""

# Run comparison script
python scripts/compare_simple_vs_weighted_eye_enhancer.py

echo ""
echo "=============================================="
echo "Job Completed: $(date)"
echo "=============================================="
