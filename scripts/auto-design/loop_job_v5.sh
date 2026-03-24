#!/usr/bin/env bash
#SBATCH --job-name=autodesign_v5
#SBATCH --partition=cpu
#SBATCH --mem=4G
#SBATCH --cpus-per-task=1
#SBATCH --time=23:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/logs/auto-design/loop_v5_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/logs/auto-design/loop_v5_%j.err
#
# AutoDesign V5 loop — fresh results in auto_design/v5/
# New metric:    log_specificity = T - B  (ε-free)
# New objective: simple  (directly optimizes T - B)
# Early stopping: improvement-based (not absolute threshold)
#
# Submit:
#   sbatch scripts/auto-design/loop_job_v5.sh
#
# Monitor:
#   tail -f logs/auto-design/loop_v5_<timestamp>/stdout.log
#   cat auto_design/v5/results.tsv

set -euo pipefail

# Use SLURM_SUBMIT_DIR when running inside SLURM (BASH_SOURCE[0] points to /var/spool copy)
REPO_ROOT="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"

echo "[loop-job] Started: $(date)"
echo "[loop-job] Node: $(hostname)"
echo "[loop-job] Repo:  ${REPO_ROOT}"

module load anaconda
module load data.science
conda activate gReLu

export ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:?Need ANTHROPIC_API_KEY set}"

cd "${REPO_ROOT}"

python scripts/auto-design/agent_loop.py \
    --work-dir   auto_design/v5 \
    --program    auto_design/v5/program_mhb.md \
    --max-experiments 20 \
    --target-score    0.90

echo "[loop-job] Finished: $(date)"
