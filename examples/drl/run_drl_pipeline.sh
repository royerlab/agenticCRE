#!/bin/bash
#SBATCH --job-name=drl-cre-design
#SBATCH --output=slurm_%j.out
#SBATCH --error=slurm_%j.err
#SBATCH --gres=gpu:1
#SBATCH --mem=32G
#SBATCH --time=6:00:00
#SBATCH --partition=gpu

# =============================================================================
# drl CRE Design Pipeline
#
# Runs the full 3-step pipeline:
#   01b: Tile 6.35kb region → specificity landscape (~15 min)
#   02:  Multi-seed optimization → best designs (~2-3 hours)
#   03:  Motif analysis → hypothesis generation (~30 min)
#
# Usage:
#   cd examples/drl/
#   sbatch run_drl_pipeline.sh
#
# Total GPU time: ~3-4 hours
# =============================================================================

set -euo pipefail

echo "============================================"
echo "drl CRE Design Pipeline"
echo "Job ID: ${SLURM_JOB_ID}"
echo "Node:   $(hostname)"
echo "GPU:    $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'N/A')"
echo "Start:  $(date)"
echo "============================================"

# --- Environment ---
module load anaconda 2>/dev/null || true
module load data.science 2>/dev/null || true
conda activate gReLu

# --- Paths ---
# SLURM_SUBMIT_DIR is the directory where sbatch was called
SCRIPT_DIR="${SLURM_SUBMIT_DIR}"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

cd "${SCRIPT_DIR}"
export PYTHONPATH="${REPO_ROOT}/src:${PYTHONPATH:-}"

echo ""
echo "Working dir: ${SCRIPT_DIR}"
echo "Repo root:   ${REPO_ROOT}"
echo "PYTHONPATH:   ${PYTHONPATH}"
echo ""

# --- Step 1b: Tile the 6.35 kb region ---
echo "============================================"
echo "[Step 1b] Tiling 6.35 kb drl region"
echo "Started: $(date)"
echo "============================================"

python -m jupytext --to notebook --set-kernel python3 --execute 01b_tile_6kb_region.py -o 01b_tile_6kb_region.ipynb

echo ""
echo "[Step 1b] Done: $(date)"
echo "Output files:"
ls -la specificity_landscape.png top_tiles.fasta top_tile_seeds.json tiling_scores.csv 2>/dev/null || echo "  (some outputs missing)"
echo ""

# --- Step 2: Multi-seed optimization ---
echo "============================================"
echo "[Step 2] Multi-seed optimization"
echo "Started: $(date)"
echo "============================================"

python -m jupytext --to notebook --set-kernel python3 --execute 02_design_lpm_cre.py -o 02_design_lpm_cre.ipynb

echo ""
echo "[Step 2] Done: $(date)"
echo "Output files:"
ls -la optimization_*.csv best_designs.fasta convergence_comparison.png cross_prediction_24hpf.png 2>/dev/null || echo "  (some outputs missing)"
echo ""

# --- Step 3: Motif analysis ---
echo "============================================"
echo "[Step 3] Motif analysis"
echo "Started: $(date)"
echo "============================================"

python -m jupytext --to notebook --set-kernel python3 --execute 03_motif_analysis.py -o 03_motif_analysis.ipynb

echo ""
echo "[Step 3] Done: $(date)"
echo "Output files:"
ls -la motif_heatmap.png motif_positions.png 2>/dev/null || echo "  (some outputs missing)"
echo ""

# --- Summary ---
echo "============================================"
echo "Pipeline complete!"
echo "Finished: $(date)"
echo "============================================"
echo ""
echo "Key outputs:"
echo "  specificity_landscape.png   — 6.35 kb tiling landscape"
echo "  top_tiles.fasta             — top specificity tiles"
echo "  convergence_comparison.png  — seed convergence trajectories"
echo "  cross_prediction_24hpf.png  — temporal transfer"
echo "  best_designs.fasta          — optimized sequences"
echo "  motif_heatmap.png           — TF motif presence"
echo "  motif_positions.png         — motif positions in best design"
