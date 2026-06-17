#!/bin/bash
#SBATCH --job-name=celltype_analysis
#SBATCH --output=slurm_celltype_analysis_%j.log
#SBATCH --error=slurm_celltype_analysis_%j.err
#SBATCH --time=01:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4

echo "=========================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Job Name: $SLURM_JOB_NAME"
echo "Node: $SLURMD_NODENAME"
echo "Start Time: $(date)"
echo "=========================================="
echo

# Load modules
module load anaconda
module load data.science

# Activate environment
source activate single-cell-base

# Check Python and GPU
echo "Python: $(which python)"
echo "CUDA available: $(python -c 'import torch; print(torch.cuda.is_available())')"
if command -v nvidia-smi &> /dev/null; then
    echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader | head -n1)"
fi
echo

# Change to script directory
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/reports/muscle_promoters_decima_zf

echo "=========================================="
echo "STEP 1: Extract per-cell-type activities"
echo "=========================================="
echo

python analyze_celltype_activities.py

if [ $? -eq 0 ]; then
    echo
    echo "=========================================="
    echo "STEP 2: Create visualizations"
    echo "=========================================="
    echo

    python visualize_celltype_activities.py

    if [ $? -eq 0 ]; then
        echo
        echo "=========================================="
        echo "SUCCESS: All analyses complete!"
        echo "=========================================="
        echo
        echo "Generated files:"
        ls -lh celltype_activities*.csv enhanced_specificity*.png celltype_activity*.png leakiness*.png start_vs_final*.png activity_heatmap*.png 2>/dev/null
    else
        echo "ERROR: Visualization failed"
        exit 1
    fi
else
    echo "ERROR: Cell type analysis failed"
    exit 1
fi

echo
echo "=========================================="
echo "Job finished at: $(date)"
echo "=========================================="
