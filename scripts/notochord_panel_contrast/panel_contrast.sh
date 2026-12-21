#!/bin/bash
# Score a FASTA against both notochord head panels on the Zebrahub Decima checkpoint.
#
#   sbatch scripts/notochord_panel_contrast/panel_contrast.sh <in.fasta> <out.json>
#
# Submit from the repository root. SLURM copies this script to /var/spool, so the
# root comes from SLURM_SUBMIT_DIR and never from BASH_SOURCE.
#SBATCH --job-name=panel_contrast
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=12G
#SBATCH --time=00:40:00
#SBATCH --exclude=gpu-i-1
#SBATCH --output=%x_%j.out
set -euo pipefail

IN=${1:?usage: panel_contrast.sh <in.fasta> <out.json>}
OUT=${2:?usage: panel_contrast.sh <in.fasta> <out.json>}
ROOT=${SLURM_SUBMIT_DIR:-$PWD}

cd "$ROOT"
source ./scripts/activate_grelu.sh
./scripts/assert_agenticcre_tree.sh
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

# Lustre has no POSIX locking, so keep the cache node-local and per job.
export XDG_CACHE_HOME="/tmp/agenticcre-cache-$USER-${SLURM_JOB_ID:-$$}"

mkdir -p "$(dirname "$OUT")"
python scripts/notochord_panel_contrast/panel_contrast.py "$IN" "$OUT"
