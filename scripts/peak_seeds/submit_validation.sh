#!/bin/bash
#SBATCH --job-name=peak-seed-validate
#SBATCH --time=02:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=100G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"
#SBATCH --output=results/peak-seeds/logs/validate_%j.out
#SBATCH --error=results/peak-seeds/logs/validate_%j.err

# Validate peak seeds with DanioDecima predictions.
# Runs all 5 tissue types sequentially on a single GPU (~250 forward passes, ~30 min).
#
# Usage:
#   cd /path/to/agenticCRE-ATAC-peak-seeds
#   mkdir -p results/peak-seeds/logs
#   sbatch scripts/peak_seeds/submit_validation.sh
#
# To run a single tissue:
#   sbatch scripts/peak_seeds/submit_validation.sh --tissue muscle

set -e

# --- Environment setup ---
REPO_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$REPO_DIR"

# Genomepy cache isolation (avoid corruption)
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}"
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
rm -rf ~/.local/share/genomepy ~/.cache/genomepy

module load anaconda
module load data.science
set +e; conda activate gReLu; set -e

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

# PyTorch performance
export PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512

echo "=== Peak Seed DanioDecima Validation ==="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Repo: $REPO_DIR"
echo "Time: $(date)"
echo ""

# Pass through any extra arguments (e.g., --tissue muscle)
python scripts/peak_seeds/03_validate_seeds_decima.py "$@"

echo ""
echo "=== Validation complete ==="
echo "Time: $(date)"
