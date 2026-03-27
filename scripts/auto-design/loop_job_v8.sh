#!/usr/bin/env bash
#SBATCH --job-name=autodesign_v8
#SBATCH --partition=cpu
#SBATCH --mem=4G
#SBATCH --cpus-per-task=1
#SBATCH --time=48:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/logs/auto-design/loop_v8_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/logs/auto-design/loop_v8_%j.err
#
# AutoDesign V8 loop — targeted exploitation of known basins
#
# Key changes from V7:
#   - warm_start_id bug FIXED: trajectory-based lookup, round-suffix supported
#   - Local optimum rule in program: 2+ identical log_spec → EXHAUSTED, move on
#   - Screening at 100 steps with relaxed checkpoints [60,0.05][80,0.15]
#   - Priority queue hard-coded in program (agent follows order, doesn't re-derive)
#   - P0: en2a Stage B→C (warm from exp_170132 → hybrid_ratio) — key untested path
#   - P1: pax2a re-screen at 100 steps (40-step kill was premature in V7)
#   - P2: gbx2 re-screen at 100 steps (same reason)
#   - Max 20 experiments; target log_spec ≥ 1.9
#
# Submit:
#   sbatch scripts/auto-design/loop_job_v8.sh
#
# Monitor:
#   tail -f logs/auto-design/loop_v8_<jobid>.err
#   cat auto_design/v8/results.tsv

set -euo pipefail

REPO_ROOT="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"

echo "[loop-job] Started: $(date)"
echo "[loop-job] Node:    $(hostname)"
echo "[loop-job] Repo:    ${REPO_ROOT}"
echo "[loop-job] Version: V8 (targeted exploitation, warm_start_id fixed)"

module load anaconda
module load data.science
conda activate gReLu

export ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:?Need ANTHROPIC_API_KEY set}"

cd "${REPO_ROOT}"

python scripts/auto-design/agent_loop.py \
    --work-dir        auto_design/v8 \
    --program         auto_design/v8/program_mhb.md \
    --max-experiments 20 \
    --target-score    0.92

echo "[loop-job] Finished: $(date)"
