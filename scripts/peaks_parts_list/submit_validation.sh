#!/bin/bash
#SBATCH --job-name=ppl-validate
#SBATCH --time=01:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=80G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"
#SBATCH --output=results/peaks-parts-list/logs/validate_%j.out
#SBATCH --error=results/peaks-parts-list/logs/validate_%j.err

# DanioDecima forward pass for parts-list candidate peaks.
# Defaults to running all tissues sequentially; pass --tissue to restrict.
#
# Usage:
#   sbatch scripts/peaks_parts_list/submit_validation.sh                    # all tissues
#   sbatch scripts/peaks_parts_list/submit_validation.sh --tissue midbrain_hindbrain_boundary

set -e

REPO_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$REPO_DIR"
mkdir -p results/peaks-parts-list/logs

# Per-job genomepy cache (do NOT rm ~/.cache/genomepy — kills parallel jobs).
export GENOMEPY_CACHE_DIR="${TMPDIR:-/tmp}/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="${TMPDIR:-/tmp}/genomepy_config_${SLURM_JOB_ID}"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

module load anaconda
module load data.science
set +e; conda activate gReLu; set -e

# Prepend conda libs so our libstdc++ wins over the R module's (GLIBCXX_3.4.30).
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"

# DanioCell V3 task schema (`identity.super` celltype col, `stage.group` timepoint col)
# is supported by the daniocell-branch agenticcre source. The gReLu env's editable
# install currently points at agenticCRE-support-mammalian (older schema). Prepending
# the daniocell src dir to PYTHONPATH overrides for this run only — does not modify
# the shared env. AGENTICCRE_SRC_OVERRIDE can be set externally to switch.
AGENTICCRE_SRC_OVERRIDE="${AGENTICCRE_SRC_OVERRIDE:-/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell/src}"
if [ -d "$AGENTICCRE_SRC_OVERRIDE" ]; then
    export PYTHONPATH="$AGENTICCRE_SRC_OVERRIDE:${PYTHONPATH:-}"
    echo "PYTHONPATH override: $AGENTICCRE_SRC_OVERRIDE (V3 daniocell schema)"
fi

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
export PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512
export AGENTICCRE_EXECUTION_MODE=direct

echo "=== Parts-list DanioDecima validation ==="
echo "Job: $SLURM_JOB_ID  Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo N/A)"
echo "Time: $(date)"
echo ""

python scripts/peaks_parts_list/03_validate_seeds_decima.py "$@"

echo ""
echo "=== Done $(date) ==="
