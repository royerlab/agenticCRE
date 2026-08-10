#!/usr/bin/env bash
#SBATCH --job-name=mamm-live-bio
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --output=results/mammalian_live/live_biologist_%j.out
#SBATCH --error=results/mammalian_live/live_biologist_%j.out
#
# Live human/mouse agent runs: orchestrator + biologist only, no ISM.
#
# GPU is needed because the run ends in a real prediction (CATlas / Borzoi
# forward pass). --exclude=gpu-i-1 is required: the pro6000 (sm_120) crashes
# gReLu torch with "no kernel image".
#
# Memory is sized for a Borzoi 524 kb context plus a Census DE fetch in the same
# process; Census alone peaked at 4.4 GB after the two-stage-fetch fix.

set -uo pipefail

REPO_ROOT="${SLURM_SUBMIT_DIR:-$(pwd)}"
cd "$REPO_ROOT" || exit 1
mkdir -p results/mammalian_live logs/mammalian_live_biologist

# shellcheck disable=SC1091
source scripts/activate_grelu.sh "$REPO_ROOT"

# The MCP servers already run on this GPU node; inner SLURM submission would
# create job dirs under a node-local /tmp that the outer job cannot read.
export AGENTICCRE_EXECUTION_MODE=direct
# Shared NFS so any tool that does poll for CSVs can see them.
export AGENTICCRE_SLURM_OUTPUT_DIR="$REPO_ROOT/results/mammalian_live"

echo "host=$(hostname) job=${SLURM_JOB_ID:-none}"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null
python -c "import agenticcre; print('agenticcre ->', agenticcre.__file__)"
echo "ANTHROPIC_API_KEY set: $([ -n "${ANTHROPIC_API_KEY:-}" ] && echo yes || echo NO)"
echo "---------------------------------------------------------------"

python scripts/e2e-tests/mammalian_live_biologist_eval.py \
    --tasks "${TASKS:-human_cardiomyocyte,human_hepatocyte,mouse_cardiomyocyte}" \
    --max-turns "${MAX_TURNS:-40}" \
    --log-dir logs/mammalian_live_biologist \
    --out results/mammalian_live/live_biologist_eval.json
rc=$?
echo "---------------------------------------------------------------"
echo "exit_code=$rc"
exit $rc
