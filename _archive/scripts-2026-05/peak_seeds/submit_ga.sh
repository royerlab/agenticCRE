#!/bin/bash
#SBATCH --job-name=peak-seed-ga
#SBATCH --time=20:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=100G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"
#SBATCH --output=results/peak-seeds/logs/ga_%j.out
#SBATCH --error=results/peak-seeds/logs/ga_%j.err

# Run GA for a single tissue type.
#
# Usage:
#   cd /path/to/agenticCRE-ATAC-peak-seeds
#   mkdir -p results/peak-seeds/logs
#
#   # Single tissue
#   sbatch scripts/peak_seeds/submit_ga.sh muscle
#
#   # All 5 tissues (submit 5 jobs)
#   for tissue in midbrain_hindbrain_boundary muscle notochord hematopoietic neuron_eye; do
#       sbatch scripts/peak_seeds/submit_ga.sh $tissue
#   done

set -e

TISSUE="${1:?Usage: sbatch submit_ga.sh <tissue_name>}"

REPO_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$REPO_DIR"

# Environment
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
export PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512

echo "=== GA: $TISSUE ==="
echo "Job: $SLURM_JOB_ID, Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Time: $(date)"
echo ""

python scripts/peak_seeds/ga/genetic_algorithm.py \
    --tissue "$TISSUE" \
    --generations 10 \
    --population-size 50 \
    --crossover-rate 0.7 \
    --mutation-rate 0.01 \
    --elitism 10 \
    --seed 42

echo ""
echo "=== GA complete ==="
echo "Time: $(date)"
