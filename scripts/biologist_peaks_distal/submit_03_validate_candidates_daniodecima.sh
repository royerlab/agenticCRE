#!/bin/bash
#SBATCH --job-name=bpd-decima
#SBATCH --time=00:45:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=60G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200|l40s|a100"
#SBATCH --output=analysis/biologist_peaks_distal_mhb/daniodecima_validation/slurm_%j.out
#SBATCH --error=analysis/biologist_peaks_distal_mhb/daniodecima_validation/slurm_%j.err

# DanioDecima (DanioCell-fine-tuned) forward pass on the biologist sub-agent's
# MHB candidate panel.
#
# Usage:
#   sbatch scripts/biologist_peaks_distal/submit_03_validate_candidates_daniodecima.sh \
#       <path-to-biologist_report.json>

set -e

REPO_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$REPO_DIR"

REPORT_PATH="${1:?Usage: sbatch submit_03_validate_candidates_daniodecima.sh <report.json>}"
OUTPUT_DIR="analysis/biologist_peaks_distal_mhb/daniodecima_validation"
mkdir -p "$OUTPUT_DIR"

# Per-job genomepy cache (do NOT rm ~/.cache/genomepy — kills parallel jobs).
export GENOMEPY_CACHE_DIR="${TMPDIR:-/tmp}/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="${TMPDIR:-/tmp}/genomepy_config_${SLURM_JOB_ID}"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

module load anaconda
module load data.science
set +e; conda activate gReLu; set -e

# Prepend conda libs so libstdc++ resolves against the conda env, not the R
# module (which lacks GLIBCXX_3.4.30). Per the gReLu env gotcha in CLAUDE.md.
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"

# V3 daniocell schema (identity.super celltype, stage.group timepoint) lives
# in the daniocell branch worktree. Prepend its src so it shadows the installed
# package for THIS run only.
AGENTICCRE_SRC_OVERRIDE="${AGENTICCRE_SRC_OVERRIDE:-/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell/src}"
if [ -d "$AGENTICCRE_SRC_OVERRIDE" ]; then
    export PYTHONPATH="$AGENTICCRE_SRC_OVERRIDE:${PYTHONPATH:-}"
    echo "PYTHONPATH override: $AGENTICCRE_SRC_OVERRIDE (V3 daniocell schema)"
fi

# DanioCell-fine-tuned checkpoint (from configs/celltype_mapping_parts_list_to_decima.yaml)
export DECIMA_CHECKPOINT_DIR="/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/daniocell_experiments_20260406_114453/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
export PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512
export AGENTICCRE_EXECUTION_MODE=direct

echo "=== Biologist-candidate DanioDecima (DanioCell) validation ==="
echo "Job: $SLURM_JOB_ID  Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo N/A)"
echo "Time: $(date)"
echo "Report: $REPORT_PATH"
echo "Output: $OUTPUT_DIR"
echo "Checkpoint: $DECIMA_CHECKPOINT_DIR"
echo ""

python scripts/biologist_peaks_distal/03_validate_candidates_daniodecima.py \
    --report "$REPORT_PATH" \
    --output "$OUTPUT_DIR" \
    --celltype "midbrain-hindbrain boundary" \
    --timepoint "14-21"

echo ""
echo "=== Done $(date) ==="
