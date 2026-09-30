#!/bin/bash
#SBATCH --job-name=bpd-zh-decima
#SBATCH --time=00:10:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=12G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200|l40s|a100"
#SBATCH --output=analysis/biologist_peaks_distal_mhb/zebrahub_decima_validation/slurm_%j.out
#SBATCH --error=analysis/biologist_peaks_distal_mhb/zebrahub_decima_validation/slurm_%j.err

# Zebrahub-Decima forward pass on the biologist candidate panel — same
# scale as the existing Pareto MHB master scatter so we can overlay.
#
# Usage:
#   sbatch scripts/biologist_peaks_distal/submit_03_validate_candidates_zebrahub_decima.sh \
#       <path-to-biologist_report.json>

set -e

REPO_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$REPO_DIR"

REPORT_PATH="${1:?Usage: sbatch submit_03_validate_candidates_zebrahub_decima.sh <report.json>}"
OUTPUT_DIR="analysis/biologist_peaks_distal_mhb/zebrahub_decima_validation"
mkdir -p "$OUTPUT_DIR"

export GENOMEPY_CACHE_DIR="${TMPDIR:-/tmp}/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="${TMPDIR:-/tmp}/genomepy_config_${SLURM_JOB_ID}"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"

module load anaconda
module load data.science
set +e; conda activate gReLu; set -e

export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"

# Zebrahub Decima uses the standard schema; no PYTHONPATH override needed
# (the installed agenticcre supports it). Per CLAUDE.md the override is
# only for DanioCell V3 task schema.

export DECIMA_CHECKPOINT_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-2}"
export PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512
export AGENTICCRE_EXECUTION_MODE=direct

echo "=== Biologist-candidate Zebrahub-Decima validation ==="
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
    --celltype "midbrain hindbrain boundary" \
    --timepoint "16hpf"

echo ""
echo "=== Done $(date) ==="
