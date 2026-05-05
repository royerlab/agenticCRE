#!/bin/bash
# Submit parts-list ISM sweep as a SLURM array job.
#
# Self-submitting: first run enumerates conditions, then re-executes as an
# array job that dispatches one condition per task.
#
# Usage:
#   bash scripts/peaks_parts_list/04_submit_ism_sweep.sh <tissue_name>
#   e.g. bash scripts/peaks_parts_list/04_submit_ism_sweep.sh muscle
#
# Prereqs (all run on login node):
#   python scripts/peaks_parts_list/01_select_candidates.py --tissue <tissue>
#   python scripts/peaks_parts_list/02_extract_motif_centered_windows.py --tissue <tissue>
#   # 03 (Decima validation) and endogenous-seed prep are optional but recommended

set -e

TISSUE="${1:?Usage: $0 <tissue_name>}"
REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_DIR"

# --- First pass: login node enumerates conditions + submits array job ---
if [ -z "${SLURM_ARRAY_TASK_ID}" ]; then
    echo "=== Parts-list ISM sweep: $TISSUE ==="

    N_CONDITIONS=$(python scripts/peaks_parts_list/05_run_ism_one_seed.py \
        --tissue "$TISSUE" --list 2>/dev/null | grep -c "^\s*\[")
    if [ "$N_CONDITIONS" -eq 0 ]; then
        echo "ERROR: No conditions found for tissue '$TISSUE'."
        echo "  Run 01_select_candidates.py and 02_extract_motif_centered_windows.py first."
        exit 1
    fi
    ARRAY_MAX=$((N_CONDITIONS - 1))
    echo "Found $N_CONDITIONS conditions (array 0-$ARRAY_MAX)"

    LOG_DIR="results/peaks-parts-list/${TISSUE}/ism_sweep/logs"
    mkdir -p "$LOG_DIR"

    exec sbatch \
        --job-name="parts-ism-${TISSUE}" \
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

# --- Second pass: GPU node runs one condition ---
REPO_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$REPO_DIR"

# Per-task genomepy cache (avoid cross-array-task collisions; do NOT rm ~/.cache/genomepy).
export GENOMEPY_CACHE_DIR="${TMPDIR:-/tmp}/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="${TMPDIR:-/tmp}/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

module load anaconda
module load data.science
set +e; conda activate gReLu; set -e

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
export PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512
# The MCP server is NOT running here; decima_optimize is called in-process.
# Still set execution mode to direct in case any helper checks it.
export AGENTICCRE_EXECUTION_MODE=direct

echo "=== Task $SLURM_ARRAY_TASK_ID  ($TISSUE) ==="
echo "Job: $SLURM_JOB_ID, Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo N/A)"
echo "Time: $(date)"
echo ""

python scripts/peaks_parts_list/05_run_ism_one_seed.py \
    --tissue "$TISSUE" \
    --condition-idx "$SLURM_ARRAY_TASK_ID"

echo ""
echo "=== Task $SLURM_ARRAY_TASK_ID complete ==="
echo "Time: $(date)"
