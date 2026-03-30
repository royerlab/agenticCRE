#!/bin/bash
# Submit ISM polishing jobs as SLURM array.
#
# Self-submitting: first run computes condition count, then re-submits as array job.
#
# Usage:
#   cd /path/to/agenticCRE-ATAC-peak-seeds
#   bash scripts/peak_seeds/submit_ism_polishing.sh <tissue_name>
#
# Example:
#   bash scripts/peak_seeds/submit_ism_polishing.sh muscle
#   bash scripts/peak_seeds/submit_ism_polishing.sh midbrain_hindbrain_boundary

set -e

TISSUE="${1:?Usage: $0 <tissue_name>}"
REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_DIR"

# --- First pass: login node (no SLURM_ARRAY_TASK_ID) ---
if [ -z "${SLURM_ARRAY_TASK_ID}" ]; then
    echo "=== ISM Polishing: $TISSUE ==="

    # Count conditions (dry-run)
    N_CONDITIONS=$(python scripts/peak_seeds/04_run_ism_polishing.py \
        --tissue "$TISSUE" --list-conditions 2>/dev/null | grep -c "^\s*\[")
    ARRAY_MAX=$((N_CONDITIONS - 1))

    if [ "$N_CONDITIONS" -eq 0 ]; then
        echo "ERROR: No conditions found for tissue '$TISSUE'"
        echo "Did you run 01 and 02 scripts first?"
        exit 1
    fi

    echo "Found $N_CONDITIONS conditions (array 0-$ARRAY_MAX)"

    # Create log directory
    LOG_DIR="results/peak-seeds/${TISSUE}/ism_polishing/logs"
    mkdir -p "$LOG_DIR"

    # Submit array job
    exec sbatch \
        --job-name="ism-polish-${TISSUE}" \
        --time=04:00:00 \
        --partition=gpu \
        --ntasks=1 \
        --cpus-per-task=4 \
        --mem=100G \
        --gres=gpu:1 \
        --constraint="h100|h200" \
        --output="${LOG_DIR}/ism_%A_%a.out" \
        --error="${LOG_DIR}/ism_%A_%a.err" \
        --array="0-${ARRAY_MAX}" \
        "$0" "$TISSUE"
fi

# --- Second pass: GPU node (SLURM array task) ---
REPO_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$REPO_DIR"

# Environment
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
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

echo "=== ISM Polishing: $TISSUE, task $SLURM_ARRAY_TASK_ID ==="
echo "Job: $SLURM_JOB_ID, Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Time: $(date)"
echo ""

python scripts/peak_seeds/04_run_ism_polishing.py \
    --tissue "$TISSUE" \
    --condition-idx "$SLURM_ARRAY_TASK_ID"

echo ""
echo "=== Task $SLURM_ARRAY_TASK_ID complete ==="
echo "Time: $(date)"
