#!/bin/bash
#SBATCH --job-name=reproduce_adaxial
#SBATCH --output=logs/reproduce_adaxial_%j.out
#SBATCH --error=logs/reproduce_adaxial_%j.err
#SBATCH --time=04:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=100G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"

# ---------------------------------------------------------------------------
# Reproduce the baseline's adaxial_cell directed evolution (Human_Decima_0)
#
# This calls the baseline's actual 00_evolve_combined.py script with the exact
# same parameters from 00_submit_evolve_combined.sh (analysis_25ct_20250619).
#
# Expected: specificity ~9.70 after 100 rounds (~80 min)
# Reference: evolved_25ct_20250619/evolved_25ct_20250619_220840/
# ---------------------------------------------------------------------------

set -euo pipefail

# --- Environment setup (matching the baseline's 00_submit_evolve_combined.sh) ---

# Genomepy cache: per-job tmpdir to avoid corruption
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}"
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

# Load environment
module load anaconda
module load data.science
conda activate gReLu

# Prevent user-site torch from conflicting with conda env's torchvision
export PYTHONNOUSERSITE=1

# PyTorch optimizations (matching Baseline)
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

# --- Paths ---

# the baseline's actual evolution script (verified identical to his original)
EVOLVE_SCRIPT="/hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/00_evolve_combined.py"

# Human_Decima_0 checkpoint (our default, same as the baseline's analysis_25ct_20250619)
MODEL_DIR="/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Data directory (same as Baseline)
DATA_DIR="/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/data/celltypes_chrom_split_v1"

# Output
OUTPUT_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/reproduce-adaxial-cell"
mkdir -p "$OUTPUT_DIR"

# --- Job info ---

echo "========================================"
echo "REPRODUCE: Baseline adaxial_cell (Human_Decima_0)"
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Start time: $(date)"
echo ""
echo "Script: $EVOLVE_SCRIPT"
echo "Model: $MODEL_DIR"
echo "Data: $DATA_DIR"
echo "Output: $OUTPUT_DIR"
echo "========================================"

# --- Run evolution with EXACT same parameters as 00_submit_evolve_combined.sh ---

python "$EVOLVE_SCRIPT" \
    --device 0 \
    --model_dir "$MODEL_DIR" \
    --data_dir "$DATA_DIR" \
    --output_dir "$OUTPUT_DIR" \
    --target_celltype "adaxial cell" \
    --timepoint "16hpf" \
    --seed 42 \
    --rounds 100 \
    --sequence_length 200 \
    --early_stopping_patience 50 \
    --min_improvement 0.001

echo ""
echo "========================================"
echo "Job complete at: $(date)"
echo "Output: $OUTPUT_DIR"
echo "========================================"
