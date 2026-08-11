#!/bin/bash
#SBATCH --job-name=ledidi-refix
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:25:00
#SBATCH --output=%x_%j.out
#SBATCH --error=%x_%j.err
#
# Rerun the Ledidi arm of the MHB optimizer benchmark after fix/ledidi-encoding.
#
# WHY --exclude=gpu-i-1: it is a pro6000 / sm_120 card and gReLu's torch has no
# kernel for it. The ORIGINAL Ledidi attempt died there: job 34270118 failed with
# "CUDA error: no kernel image is available for execution on the device", and
# 34270362 was the successful retry that produced the now-retracted -0.0174.
#
# RESOURCES are measured, not guessed. seff 34270362 on the retracted run:
#   Memory Utilized 2.48 GB (7.73% of the 32 GB it asked for)
#   Job Wall-clock  00:06:29
#   CPU Utilized    00:06:07 across 4 cores (23.59% efficiency)
# So 8 GB and 2 CPUs are already generous, and 25 min is ~4x the observed wall.
# This is a single-sequence run: the 31-40 GB DanioDecima figure applies to
# multi-seed ISM, not here.
#
# CONFIG is byte-identical to the retracted run except for the code under test
# and the explicit insertion_site. Everything the other five arms share is
# matched: seed42 start sequence, MHB @ 16hpf, log_gap with epsilon=0.1, EBFP
# cargo, legacy chr4 locus.
#
# NOT ISO-COMPUTE WITH ISM, and must not be presented as such. Ledidi is a
# gradient method; SI-3's own caption excludes gradient methods from the
# oracle-call axis because a gradient step is not a forward-pass equivalent. The
# comparison this run supports is Ledidi-fixed against Ledidi-broken at an
# identical configuration, which isolates the effect of the fix. Its forward-pass
# count is recorded so it can be placed on the budget axis honestly later.

set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-fix
OUTDIR="$WT/analysis/mhb-optimizer-benchmark/outputs/ledidi_fixed"

mkdir -p "$OUTDIR"
cd "$WT"
source scripts/activate_grelu.sh
export AGENTICCRE_EXECUTION_MODE=direct   # already on a GPU node; no inner SLURM
export PYTHONPATH="$WT/src:${PYTHONPATH:-}"

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

python analysis/mhb-optimizer-benchmark/run_optimizer.py \
    --method ledidi \
    --outdir "$OUTDIR" \
    --tag ledidi-post-encoding-fix
