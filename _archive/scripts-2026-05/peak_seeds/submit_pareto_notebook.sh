#!/bin/bash
#SBATCH --job-name=peak-pareto
#SBATCH --time=01:00:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=100G
#SBATCH --gres=gpu:1
#SBATCH --constraint="h100|h200"
#SBATCH --output=results/peak-seeds/logs/pareto_%j.out
#SBATCH --error=results/peak-seeds/logs/pareto_%j.err

# Run 01B_peak_seeds_vs_ism_pareto.py directly as a Python script.
# Figures are saved via plt.savefig(); tables print to stdout (SLURM .out log).
# Open the .py file in JupyterLab (with Jupytext) for interactive inspection.
#
# Usage:
#   cd /path/to/agenticCRE-ATAC-peak-seeds
#   mkdir -p results/peak-seeds/logs
#   sbatch scripts/peak_seeds/submit_pareto_notebook.sh

set -e

REPO_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$REPO_DIR"

# --- Environment ---
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}"
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
rm -rf ~/.local/share/genomepy ~/.cache/genomepy

module load anaconda
module load data.science
set +e; conda activate gReLu; set -e

export PYTHONNOUSERSITE=1
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512
export MPLBACKEND=Agg

echo "=== Peak Seeds vs ISM Pareto ==="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $(hostname)"
echo "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Time: $(date)"
echo ""

python scripts/peak_seeds/01B_peak_seeds_vs_ism_pareto.py

echo ""
echo "=== Done ==="
echo "Figures: results/peak-seeds/figures/"
echo "Time: $(date)"
