#!/bin/bash
#SBATCH --job-name=beta-sweep
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --output=analysis/multitarget-beta-sweep/outputs/logs/%x_%A_%a.out
#SBATCH --error=analysis/multitarget-beta-sweep/outputs/logs/%x_%A_%a.err
#
# One array task per arm of arms.tsv. --array and --time are passed on the
# sbatch command line by submit_sweep.sh, because the affordable round count is
# measured by probe.sbatch rather than assumed.
#
# --exclude=gpu-i-1: pro6000 / sm_120 has no gReLu torch kernel (job 34270118
#   died there).
# --mem=16G: the ISM path holds one 524 kb window plus the model; the SI-3 arms
#   measured 0.93-2.36 GB of host RAM on 8G, and the probe records the GPU peak.
#   16G is the short-job margin, right-sized down after the first seff.
# BETA_SWEEP_ROUNDS is required: an unset round count would silently run 0 rounds.

set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-beta-sweep
SWEEP="$WT/analysis/multitarget-beta-sweep"
ARMS="$SWEEP/arms.tsv"

: "${BETA_SWEEP_ROUNDS:?set BETA_SWEEP_ROUNDS (measured by probe.sbatch)}"

cd "$WT"
source scripts/activate_grelu.sh
export AGENTICCRE_EXECUTION_MODE=direct
export PYTHONPATH="$WT/src:${PYTHONPATH:-}"

# ~/.cache is symlinked to Lustre (no POSIX file locking); genomepy's sqlite
# diskcache races between concurrent array tasks. Per-task cache on node scratch.
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/agenticcre_cache_${SLURM_JOB_ID:-$$}"
mkdir -p "$XDG_CACHE_HOME"

# Read this task's arm. Line 1 of arms.tsv is the header, so the array index
# maps to line index+1.
read -r IDX LEVEL BETA START BLOCK < <(awk -v n="$SLURM_ARRAY_TASK_ID" \
    'NR == n + 1 {print $1, $2, $3, $4, $5}' "$ARMS")
if [[ -z "${LEVEL:-}" ]]; then
  echo "no arm at array index $SLURM_ARRAY_TASK_ID in $ARMS" >&2
  exit 2
fi
if [[ "$IDX" != "$SLURM_ARRAY_TASK_ID" ]]; then
  echo "arms.tsv idx $IDX != array index $SLURM_ARRAY_TASK_ID" >&2
  exit 2
fi

OUTDIR="$SWEEP/outputs/runs/${LEVEL}_beta${BETA}_s${START}"
mkdir -p "$OUTDIR"

echo "arm $IDX: level=$LEVEL beta=$BETA start=$START block=$BLOCK rounds=$BETA_SWEEP_ROUNDS"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
python -c "import agenticcre; print('agenticcre:', agenticcre.__file__)"

python "$SWEEP/run_beta_arm.py" \
    --level "$LEVEL" \
    --beta "$BETA" \
    --rounds "$BETA_SWEEP_ROUNDS" \
    --start-index "$START" \
    --outdir "$OUTDIR"
