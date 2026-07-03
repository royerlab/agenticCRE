#!/bin/bash
#SBATCH --job-name=notochord-16hpf
#SBATCH --partition=cpu
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=12:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design/logs/notochord_16hpf_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design/logs/notochord_16hpf_%j.err
#
# CPU COORDINATOR for the notochord@16hpf headless design run.
#
# Runs the AgenticCRE agent (orchestrator + biologist + ml-scientist +
# comp-biologist) reasoning on a CPU node. Every GPU tool call — biologist
# predict_activity, the ISM optimization (decima_optimize_seeds), comp-bio
# re-score — is submitted as its OWN GPU SLURM child job via
# AGENTICCRE_EXECUTION_MODE=slurm. This keeps GPUs free except while ISM runs
# and gives per-ISM child-job logs (slurm_%j.out/.err).
#
# Headless / non-interactive: agenticcre design --no-ui --engine sdk goes
# through AgenticCREAgent.run(confirm_design_plan=False, clarify_at_start=False),
# so no AskUserQuestion is fired — the agent uses commit-never-defer grounding.
#
# Submit from the worktree root:
#   cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design
#   mkdir -p logs
#   sbatch submit_notochord_16hpf.sh

set -eo pipefail

WORKTREE=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-design
cd "$WORKTREE"
echo "[setup] job ${SLURM_JOB_ID:-?} on ${SLURMD_NODENAME:-$(hostname)} at $(date)"

# module + conda gReLu + LD_LIBRARY_PATH + PYTHONPATH shadow (THIS worktree) + unset CLAUDECODE
source scripts/activate_grelu.sh

# Child GPU jobs resolve agenticcre from THIS worktree (slurm_tool_runner.sh reads this).
export AGENTICCRE_REPO_ROOT="$WORKTREE"
# Coordinator is itself a SLURM job (SLURM_JOB_ID set) → AUTO would route GPU tools
# to direct (no GPU on this CPU node). Force slurm so GPU tools submit child GPU jobs.
export AGENTICCRE_EXECUTION_MODE=slurm
# Steer child GPU jobs off the pro6000 sm_120 node (crashes gReLu PyTorch).
export AGENTICCRE_SLURM_EXCLUDE=gpu-i-1

# Durable run dir on shared NFS (coordinator polls, GPU nodes write). Keyed on the
# coordinator job id so it is predictable from outside for monitoring.
RESULTS_ROOT="${AGENTICCRE_RESULTS_ROOT:-/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results}"
RUN_DIR="$RESULTS_ROOT/notochord_16hpf/job_${SLURM_JOB_ID}"
mkdir -p "$RUN_DIR/ism_csv"
export AGENTICCRE_SLURM_OUTPUT_DIR="$RUN_DIR/ism_csv"   # ISM CSVs + child slurm_%j.out/.err + mcp_diagnostics.log

echo "[setup] REPO_ROOT=$AGENTICCRE_REPO_ROOT"
echo "[setup] EXECUTION_MODE=$AGENTICCRE_EXECUTION_MODE"
echo "[setup] RUN_DIR=$RUN_DIR"
echo "[setup] SLURM_OUTPUT_DIR=$AGENTICCRE_SLURM_OUTPUT_DIR"
echo "[setup] ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:+set (${#ANTHROPIC_API_KEY} chars)}"
python -c "import agenticcre; print('[setup] agenticcre from', agenticcre.__file__)"

echo ""
echo "================================================================"
echo "notochord@16hpf headless design — CPU coordinator + child GPU jobs"
echo "================================================================"

PYTHONUNBUFFERED=1 agenticcre design \
    "design synthetic enhancer for zebrafish notochord in 16hpf stage" \
    --organism zebrafish \
    --engine sdk \
    --no-ui \
    --execution slurm \
    --model claude-opus-4-7 \
    --max-turns 150 \
    --output "$RUN_DIR"

echo ""
echo "[done] $(date)"
echo "RUN_DIR=$RUN_DIR"
