#!/usr/bin/env bash
#SBATCH --job-name=cre-access-ref
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=02:00:00
#SBATCH --no-requeue
#SBATCH --exclude=gpu-i-1
set -euo pipefail
: "${ACCESS_STUDY_ROOT:?Specify frozen study root}"
export PYTHONDONTWRITEBYTECODE=1
export LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib
export OMP_NUM_THREADS=8
export MKL_NUM_THREADS=8
exec /home/yang-joon.kim/.conda/envs/gReLu/bin/python -B \
    "$ACCESS_STUDY_ROOT/code/reference_preflight.py" \
    --snapshot /hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-harness-comparison/20261008T210217Z-output-fixed-staged/snapshot \
    --paths-file /hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-harness-comparison/20261008T210217Z-output-fixed-staged/snapshot/configs/paths.yaml \
    --inputs "$ACCESS_STUDY_ROOT/input_manifest.json" \
    --output-root "$ACCESS_STUDY_ROOT/reference"
