#!/bin/bash
#SBATCH --job-name=reproduce_mhb
#SBATCH --output=logs/reproduce_mhb_%j.out
#SBATCH --error=logs/reproduce_mhb_%j.err
#SBATCH --time=04:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=100G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"

# ---------------------------------------------------------------------------
# Reproduce the baseline's midbrain_hindbrain_boundary directed evolution (Human_Decima_0)
#
# This calls the baseline's actual 00_evolve_combined.py script with the exact
# same parameters from 00_submit_evolve_combined.sh (analysis_25ct_20250619).
#
# Expected: specificity ~2.60 after 100 rounds
# Reference: evolved_25ct_20250619/analysis_25ct_20250619_221250/
# ---------------------------------------------------------------------------

set -euo pipefail

# --- Environment setup ---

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

# PyTorch optimizations
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

# --- Paths ---

EVOLVE_SCRIPT="/hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/00_evolve_combined.py"
MODEL_DIR="/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
DATA_DIR="/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/data/celltypes_chrom_split_v1"
OUTPUT_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/reproduce-mhb"
mkdir -p "$OUTPUT_DIR"

# --- Job info ---

echo "========================================"
echo "REPRODUCE: Baseline midbrain_hindbrain_boundary (Human_Decima_0)"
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

# --- Run evolution ---

python "$EVOLVE_SCRIPT" \
    --device 0 \
    --model_dir "$MODEL_DIR" \
    --data_dir "$DATA_DIR" \
    --output_dir "$OUTPUT_DIR" \
    --target_celltype "midbrain hindbrain boundary" \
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
