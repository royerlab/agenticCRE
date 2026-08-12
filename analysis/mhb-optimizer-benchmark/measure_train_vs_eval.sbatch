#!/bin/bash
#SBATCH --job-name=train-vs-eval
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=%x_%j.out
#SBATCH --error=%x_%j.err
#
# Does model.train() change a DanioDecima prediction enough to invalidate
# FastSeqProp-STE 0.5352 and FastSeqProp-Gumbel 0.0600? Criteria are
# pre-registered in the docstring of measure_train_vs_eval.py.
#
# --exclude=gpu-i-1: pro6000 / sm_120, no gReLu torch kernel. Job 34270118 died
# there.
#
# Resources from measured use, not guessed. seff 34270362 (a comparable
# single-sequence DanioDecima job): 2.48 GB memory, 00:06:29 wall. This script
# does ~57 forward passes rather than 541 iterations, so 20 min is ample.

set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-fix
OUTDIR="$WT/analysis/mhb-optimizer-benchmark/outputs/train_vs_eval"

mkdir -p "$OUTDIR"
cd "$WT"
source scripts/activate_grelu.sh
export AGENTICCRE_EXECUTION_MODE=direct
export PYTHONPATH="$WT/src:${PYTHONPATH:-}"

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

python analysis/mhb-optimizer-benchmark/measure_train_vs_eval.py "$OUTDIR"
