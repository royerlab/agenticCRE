#!/bin/bash
#SBATCH --job-name=muscle_design_sim_weighted
#SBATCH --output=reports/muscle_design_similarity_weighted_%j.log
#SBATCH --error=reports/muscle_design_similarity_weighted_%j.err
#SBATCH --time=04:00:00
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

# Run similarity-weighted muscle enhancer design
echo "=========================================="
echo "STARTING SIMILARITY-WEIGHTED DESIGN"
echo "=========================================="
echo ""

python scripts/design/design_muscle_enhancer_similarity_weighted.py

exit_code=$?

echo ""
echo "=========================================="
echo "Job completed with exit code: $exit_code"
echo "End Time: $(date)"
echo "=========================================="

# If successful, show where results are saved
if [ $exit_code -eq 0 ]; then
    echo ""
    echo "Results saved to:"
    echo "  - reports/muscle_promoters_similarity_weighted/"
    echo ""
    echo "Next steps:"
    echo "  1. Review optimization history CSV"
    echo "  2. Compare with simple approach results"
    echo "  3. Analyze similarity weight distribution"
fi

exit $exit_code
