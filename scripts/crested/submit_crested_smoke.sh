#!/usr/bin/env bash
#SBATCH --job-name=crested_smoke
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=00:30:00
#SBATCH --output=crested_smoke_%j.log
# OPTIONAL / PHASE 2 / ISOLATED smoke test: load DeepZebraFish for real and run
# one predict + one design. Submit from the crested worktree root.
set -euo pipefail

REPO_ROOT="${SLURM_SUBMIT_DIR:-$(pwd)}"
module load anaconda || true
# shellcheck disable=SC1091
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate crested
export KERAS_BACKEND="${KERAS_BACKEND:-torch}"
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="${REPO_ROOT}/src:${PYTHONPATH:-}"

echo "[crested] listing neuron classes"
python "${REPO_ROOT}/scripts/crested/crested_cli.py" list --contains neuron --max-rows 10

echo "[crested] predicting on a poly-A 2114bp stub"
python "${REPO_ROOT}/scripts/crested/crested_cli.py" predict --sequence "$(python -c 'print("A"*2114)')"
