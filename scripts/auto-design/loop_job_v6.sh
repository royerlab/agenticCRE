#!/usr/bin/env bash
#SBATCH --job-name=autodesign_v6
#SBATCH --partition=cpu
#SBATCH --mem=4G
#SBATCH --cpus-per-task=1
#SBATCH --time=23:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/logs/auto-design/loop_v6_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/logs/auto-design/loop_v6_%j.err

set -euo pipefail
REPO_ROOT="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"

echo "[loop-v6] Started: $(date)"
echo "[loop-v6] Node: $(hostname)"
echo "[loop-v6] Repo: ${REPO_ROOT}"

export PATH="/opt/conda/bin:$PATH"
set +e
source ~/.bashrc 2>/dev/null || true
set -e

module load anaconda     2>/dev/null || true
module load data.science 2>/dev/null || true
conda activate gReLu

export ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:?Need ANTHROPIC_API_KEY set}"
cd "${REPO_ROOT}"

python scripts/auto-design/agent_loop.py \
    --work-dir        auto_design/v6 \
    --program         auto_design/v6/program_mhb.md \
    --submit-script   scripts/auto-design/submit_experiment_v6.sh \
    --max-experiments 20 \
    --target-score    0.90
