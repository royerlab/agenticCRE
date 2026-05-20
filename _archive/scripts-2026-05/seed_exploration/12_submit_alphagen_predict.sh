#!/bin/bash
# ---------------------------------------------------------------------------
# Predict DanioDecima activity for AlphaGenome-ft sequences
#
# Short GPU job: ~50 sequences × ~30s each = ~25 min total
#
# Usage:
#   sbatch scripts/seed_exploration/12_submit_alphagen_predict.sh
# ---------------------------------------------------------------------------

#SBATCH --job-name=alphagen_predict
#SBATCH --time=00:05:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --gres=gpu:1
#SBATCH --output=results/alphagen-decima-predict/logs/predict_%j.out
#SBATCH --error=results/alphagen-decima-predict/logs/predict_%j.err

set -euo pipefail

# --- Environment ---
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
rm -rf ~/.local/share/genomepy || true
rm -rf ~/.cache/genomepy || true

module load anaconda
module load data.science
conda activate gReLu

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

# --- Paths ---
REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration"
OUTPUT_DIR="${REPO_ROOT}/results/alphagen-decima-predict"
mkdir -p "${OUTPUT_DIR}/logs"

echo "========================================"
echo "AlphaGenome-ft → DanioDecima Prediction"
echo "Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Start: $(date)"
echo "========================================"

python "${REPO_ROOT}/scripts/seed_exploration/11_predict_alphagen_sequences.py" \
    --output-dir "$OUTPUT_DIR" \
    --device 0

echo ""
echo "Done at: $(date)"
