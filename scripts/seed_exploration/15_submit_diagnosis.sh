#!/bin/bash
# Run DanioDecima per-celltype predictions for all 80 sweep sequences
# ~80 seqs × 0.3s each = ~30s total (very light job)
#SBATCH --job-name=pareto_diag
#SBATCH --time=00:05:00
#SBATCH --partition=gpu
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --gres=gpu:1

set -euo pipefail
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}"
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
rm -rf ~/.local/share/genomepy || true
rm -rf ~/.cache/genomepy || true

module load anaconda
module load data.science
conda activate gReLu

export PYTHONNOUSERSITE=1 CUDA_VISIBLE_DEVICES=0

REPO="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration"
echo "Start: $(date)"
python "${REPO}/scripts/seed_exploration/14_pareto_diagnosis.py" --predict --device 0
echo "Done: $(date)"
