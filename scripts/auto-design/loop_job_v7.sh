#!/usr/bin/env bash
#SBATCH --job-name=autodesign_v7
#SBATCH --partition=cpu
#SBATCH --mem=4G
#SBATCH --cpus-per-task=1
#SBATCH --time=48:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/logs/auto-design/loop_v7_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/logs/auto-design/loop_v7_%j.err
#
# AutoDesign V7 loop — parallel screening + fixed exploitation template
#
# Key changes from V5/V6:
#   - ISM objective: log_gap ε=0.1 → ε=0.01 → hybrid_ratio (fixed template; not LLM-chosen)
#   - Screening threshold: 40 steps (not 20; ISM ramps up at rounds 20-30)
#   - All 6 endogenous candidates tested with ε=0.1 first (V5 used simple, giving no gradient)
#   - LLM role: diagnose trajectory shape, not enumerate (start, ε) combinations
#   - Metric: log_specificity = T - B (ε-free; same as V5)
#   - Target: log_specificity > 2.0 AND T > 1.5
#
# Submit:
#   sbatch scripts/auto-design/loop_job_v7.sh
#
# Monitor:
#   tail -f logs/auto-design/loop_v7_<jobid>.out
#   cat auto_design/v7/results.tsv

set -euo pipefail

REPO_ROOT="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"

echo "[loop-job] Started: $(date)"
echo "[loop-job] Node:    $(hostname)"
echo "[loop-job] Repo:    ${REPO_ROOT}"
echo "[loop-job] Version: V7 (parallel screening + fixed exploitation template)"

module load anaconda
module load data.science
conda activate gReLu

export ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:?Need ANTHROPIC_API_KEY set}"

cd "${REPO_ROOT}"

python scripts/auto-design/agent_loop.py \
    --work-dir        auto_design/v7 \
    --program         auto_design/v7/program_mhb.md \
    --max-experiments 40 \
    --target-score    0.92

echo "[loop-job] Finished: $(date)"
