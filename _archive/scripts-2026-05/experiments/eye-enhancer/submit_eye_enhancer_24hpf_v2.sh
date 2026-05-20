#!/bin/bash
#SBATCH --job-name=eye_enh_v2
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus=1
#SBATCH --mem=32G
#SBATCH --time=3:00:00
#SBATCH --output=results/eye_enhancer_24hpf_agentV2/slurm_%j.out
#SBATCH --error=results/eye_enhancer_24hpf_agentV2/slurm_%j.err

# ============================================================================
# Eye-Specific Enhancer Design at 24hpf (V2 - AgenticCRE)
# Target: optic cup (929 cells, task 132)
# Loss: Similarity-weighted (power=2.0)
# Iterations: 50
# ============================================================================

echo "=============================================="
echo "Eye-Specific Enhancer Design (AgenticCRE V2)"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Target: optic cup at 24hpf"
echo "Loss: Similarity-weighted (power=2.0)"
echo "Iterations: 50"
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

# Set temporary cache directory
export XDG_CACHE_HOME=/tmp/cache_$SLURM_JOB_ID
mkdir -p $XDG_CACHE_HOME

# Create output directory
mkdir -p results/eye_enhancer_24hpf_agentV2/motif_analysis

# Show environment info
echo ""
echo "Environment check:"
python --version
which python
nvidia-smi --query-gpu=name,memory.total --format=csv
echo ""

# Run the design script
echo "Starting optimization..."
echo ""

python scripts/design_eye_enhancer_24hpf_v2.py

echo ""
echo "=============================================="
echo "Job Completed: $(date)"
echo "=============================================="
