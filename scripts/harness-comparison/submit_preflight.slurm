#!/usr/bin/env bash
#SBATCH --job-name=cre-preflight
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=01:00:00
#SBATCH --no-requeue
#SBATCH --exclude=gpu-i-1
set -euo pipefail
: "${STUDY_ROOT:?Set frozen STUDY_ROOT}"
SNAPSHOT_ROOT="$STUDY_ROOT/snapshot"
source "$SNAPSHOT_ROOT/scripts/activate_grelu.sh" "$SNAPSHOT_ROOT"
export PYTHONPATH="$SNAPSHOT_ROOT/src"
export PYTHONDONTWRITEBYTECODE=1
export AGENTICCRE_REPO_ROOT="$SNAPSHOT_ROOT"
export AGENTICCRE_PATHS_FILE="$SNAPSHOT_ROOT/configs/paths.yaml"
export AGENTICCRE_EXECUTION_MODE=direct
export AGENTICCRE_MAX_OPT_ITERS=20
export AGENTICCRE_MAX_OPT_INITS=2
export HDF5_USE_FILE_LOCKING=FALSE
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/agenticcre-preflight-${SLURM_JOB_ID:-local}"
mkdir -p "$XDG_CACHE_HOME"
python "$SNAPSHOT_ROOT/scripts/harness-comparison/prepare_study.py" --verify "$STUDY_ROOT"
cd "$STUDY_ROOT"
python -u "$SNAPSHOT_ROOT/scripts/harness-comparison/scientific_preflight.py" --out "$STUDY_ROOT/preflight/gpu-${SLURM_JOB_ID:-local}"
