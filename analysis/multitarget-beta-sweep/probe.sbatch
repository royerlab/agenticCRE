#!/bin/bash
#SBATCH --job-name=beta-probe
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=00:40:00
#SBATCH --output=analysis/multitarget-beta-sweep/outputs/logs/%x_%j.out
#SBATCH --error=analysis/multitarget-beta-sweep/outputs/logs/%x_%j.err
#
# Pre-flight probe for the multi-target beta sweep. No design work: it verifies
# label resolution, measures s/ISM-round on whatever GPU we get, and records
# where soft_min converges to the exact minimum.
#
# --exclude=gpu-i-1: pro6000 / sm_120 has no gReLu torch kernel.
# --mem=16G rather than the sweep's 8G because the model load and the h5ad-derived
#   task frame are the peak, and this job is short.

set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-beta-sweep
OUTDIR="$WT/analysis/multitarget-beta-sweep/outputs/probe"

mkdir -p "$OUTDIR" "$WT/analysis/multitarget-beta-sweep/outputs/logs"
cd "$WT"
source scripts/activate_grelu.sh
export AGENTICCRE_EXECUTION_MODE=direct
export PYTHONPATH="$WT/src:${PYTHONPATH:-}"

# ~/.cache is symlinked to Lustre, which has no POSIX file locking; genomepy's
# sqlite diskcache races between concurrent jobs. Per-job cache on node scratch.
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/agenticcre_cache_${SLURM_JOB_ID:-$$}"
mkdir -p "$XDG_CACHE_HOME"

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
python -c "import agenticcre; print('agenticcre:', agenticcre.__file__)"

python analysis/multitarget-beta-sweep/probe.py "$OUTDIR"
