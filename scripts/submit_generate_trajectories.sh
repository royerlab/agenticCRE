#!/usr/bin/bash
#SBATCH --job-name=gen_trajectories
#SBATCH --output=reports/generate_trajectories_%j.log
#SBATCH --error=reports/generate_trajectories_%j.err
#SBATCH --time=02:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G

# Print job information
echo "=========================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Job Name: $SLURM_JOB_NAME"
echo "Node: $SLURM_NODELIST"
echo "GPU: $CUDA_VISIBLE_DEVICES"
echo "Start Time: $(date)"
echo "=========================================="
echo ""

# Change to project directory
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Initialize conda
eval "$(/home/yang-joon.kim/miniconda3/bin/conda shell.bash hook)"

# Activate gReLu environment
conda activate gReLu

# Verify environment
echo "Python: $(which python)"
echo "Environment: $CONDA_DEFAULT_ENV"
echo "CUDA available:"
python -c "import torch; print(f'  PyTorch: {torch.__version__}'); print(f'  CUDA: {torch.cuda.is_available()}')"
echo ""

# Run trajectory generation
echo "=========================================="
echo "GENERATING SIMILARITY-WEIGHTED TRAJECTORIES"
echo "=========================================="
echo ""

python scripts/generate_similarity_weighted_trajectories.py

exit_code=$?

echo ""
echo "=========================================="
echo "Job completed with exit code: $exit_code"
echo "End Time: $(date)"
echo "=========================================="

exit $exit_code
