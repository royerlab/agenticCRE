#!/bin/bash
#SBATCH --job-name=eye_predict
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus=1
#SBATCH --mem=32G
#SBATCH --time=0:30:00
#SBATCH --output=logs/eye_predict_%j.out
#SBATCH --error=logs/eye_predict_%j.err

# Predict eye enhancer activity across all cell types and timepoints

echo "=============================================="
echo "Eye Enhancer Prediction"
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

# Set cache directory
export XDG_CACHE_HOME=/tmp/cache_$SLURM_JOB_ID
mkdir -p $XDG_CACHE_HOME

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Run prediction script
python results/eye_enhancer_24hpf/predict_all_celltypes.py

echo ""
echo "=============================================="
echo "Job Completed: $(date)"
echo "=============================================="
