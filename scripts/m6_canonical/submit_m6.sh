#!/usr/bin/env bash
#SBATCH --job-name=agenticcre-m6
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
# 16G headroom over observed peak 6.7G; ISM round count does not scale memory because ISM runs as a separate inner job.
#SBATCH --mem=16G
#SBATCH --time=8:00:00
# Logs go to a repo-relative dir (resolved relative to the submission cwd).
# `mkdir -p logs/m6` before sbatch, or pass --output/--error on the CLI.
#SBATCH --output=logs/m6/slurm_%j.out
#SBATCH --error=logs/m6/slurm_%j.err

# M6 — Canonical zebrafish E2E demo
#
# Submits the agent on a single H200/A100 GPU node. The agent receives a
# free-text MHB-enhancer prompt; we monitor the reasoning trace via the
# observation log as it progresses.
#
# Output goes under $M6_SCRATCH_BASE (default: $REPO_ROOT/results/m6):
#   ${M6_SCRATCH_BASE}/run_${SLURM_JOB_ID}/
#
# Monitor:
#   squeue -u $USER
#   tail -f logs/m6/slurm_${JOBID}.out
#   tail -f ${M6_SCRATCH_BASE}/run_${JOBID}/session_*/observation_log.jsonl
#
# After completion (success/fail):
#   seff ${JOBID}

# GPU class selection
# -------------------
# This script uses `--gres=gpu:1` (any GPU class) so it stays portable.
# Override on the sbatch command line to pin a specific class per run.
#
#   SMOKE tests (M6_ISM_ROUNDS=1, ~30 min wall):
#     L40S is sufficient. Example:
#       sbatch --gres=gpu:l40s:1 --mem=12G --time=2:00:00 scripts/m6_canonical/submit_m6.sh
#
#   PRODUCTION runs (M6_ISM_ROUNDS=100, ~4-6 h wall):
#     Prefer H100 or H200 for ISM throughput. Examples:
#       sbatch --gres=gpu:h100:1 scripts/m6_canonical/submit_m6.sh
#       sbatch --gres=gpu:h200:1 scripts/m6_canonical/submit_m6.sh
#
#   Available GPU classes on this cluster (sinfo): a100, a6000, a40,
#   h100, l40s, h200, pro6000.

set -e

# IMPORTANT: SLURM copies scripts to /var/spool/slurm; do NOT use $BASH_SOURCE
# to find the repo root. Use SLURM_SUBMIT_DIR instead.
REPO_ROOT="${SLURM_SUBMIT_DIR:-$(pwd)}"
# Walk up to the repository root if SLURM_SUBMIT_DIR points elsewhere
while [ ! -f "$REPO_ROOT/pyproject.toml" ] && [ "$REPO_ROOT" != "/" ]; do
    REPO_ROOT="$(dirname "$REPO_ROOT")"
done

# Run artifacts base. Defaults to a repo-relative results dir; override with
# $M6_SCRATCH_BASE (e.g. a scratch path) for large/transient runs.
SCRATCH_BASE="${M6_SCRATCH_BASE:-${REPO_ROOT}/results/m6}"
RUN_DIR="${SCRATCH_BASE}/run_${SLURM_JOB_ID:-local$$}"
mkdir -p "$RUN_DIR"

echo "========================================"
echo "AgenticCRE M6 — Canonical Zebrafish E2E"
echo "========================================"
echo "Job ID    : ${SLURM_JOB_ID:-(local)}"
echo "Node      : ${SLURMD_NODENAME:-$(hostname)}"
echo "GPU(s)    : ${CUDA_VISIBLE_DEVICES:-(unset)}"
echo "Date      : $(date)"
echo "Repo root : ${REPO_ROOT}"
echo "Run dir   : ${RUN_DIR}"
echo "========================================"

# Load env (HPC pattern; do NOT use 'set -u' before this)
# NOTE: `module load data.science` is intentionally NOT loaded. It prepends
# R 4.3's libstdc++ (via /hpc/apps/r/4.3/lib64) to LD_LIBRARY_PATH, which
# masks conda's newer libstdc++.so.6 and breaks `import scipy/pandas` with
# GLIBCXX_3.4.29 not found. We rely on the `gReLu` env + the explicit
# LD_LIBRARY_PATH pin below.
set +u
source /etc/profile.d/modules.sh 2>/dev/null
module load anaconda
conda activate gReLu
set -u

# Pin conda's libstdc++ ahead of anything else on LD_LIBRARY_PATH.
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"

# Ensure the right PYTHONPATH so subprocess MCP servers resolve to this worktree
export PYTHONPATH="${REPO_ROOT}/src${PYTHONPATH:+:${PYTHONPATH}}"

# AgenticCRE knobs
# AGENTICCRE_REPO_ROOT lets any inner SLURM sub-job (e.g. slurm_tool_runner.sh)
# resolve the same worktree without having to re-derive it.
export AGENTICCRE_REPO_ROOT="${REPO_ROOT}"
export AGENTICCRE_EXECUTION_MODE=direct  # we're already on a GPU node
export AGENTICCRE_SLURM_OUTPUT_DIR="${RUN_DIR}"

# CisBP PWMs for the comp-biologist's fimo_scan (revised §3.1, 2026-05-08).
# Default for zebrafish; CellOracle ships the .pfm + .motif2factors.txt
# pair on this HPC. Override via M6_CISBP_DIR if needed; otherwise the
# tool will error helpfully when motif_db="cisbp" is requested.
export AGENTICCRE_CISBP_PWM_DIR="${M6_CISBP_DIR:-${AGENTICCRE_CISBP_PWM_DIR:-}}"

# Sanity checks
echo
echo "--- environment sanity ---"
python -c "import torch; print('torch:', torch.__version__);
print('cuda  :', torch.cuda.is_available());
print('gpu   :', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'none')"
python -c "import agenticcre; print('agenticcre:', agenticcre.__file__)"

# A stored claude.ai/Console login or ANTHROPIC_API_KEY will do (#689); the
# printed line names which credential this job bills.
if ! python -m agenticcre.cli auth status; then
    echo "ERROR: no stored Claude login or ANTHROPIC_API_KEY resolved in the SLURM environment." >&2
    echo "Run 'agenticcre auth login' or export ANTHROPIC_API_KEY in ~/.bashrc or via 'sbatch --export=ALL'." >&2
    exit 2
fi

# M6_ISM_ROUNDS controls how many ISM iterations the AI/ML scientist
# sub-agent runs per random-seed ISM job. Default 1 for smoke-test runs
# (full M6.3-paper-grade should be 100). 0 = skip ISM entirely; the
# agent runs forward-pass-only on biologist candidates and reports.
M6_ISM_ROUNDS="${M6_ISM_ROUNDS:-1}"

# Default prompt (override via $M6_PROMPT). Bakes in the ISM round
# budget so the AI/ML scientist's prompt-driven workflow respects it.
if [ "${M6_ISM_ROUNDS}" = "0" ]; then
    _ISM_BUDGET_NOTE="Skip ISM entirely for this run (smoke test). Run forward-pass on the biologist's candidates only and hand to the comp-biologist with ism_designs=[]."
else
    _ISM_BUDGET_NOTE="Time budget: limit each ISM run to ${M6_ISM_ROUNDS} iteration(s) (max_iterations=${M6_ISM_ROUNDS}). This is an infrastructure smoke test, not a publication-grade run. Run 1 random-seed ISM only (not 1-3) to keep wall-time short."
fi

M6_PROMPT="${M6_PROMPT:-Design a midbrain-hindbrain-boundary (MHB) enhancer for zebrafish at 16 hours post fertilization. Target ~200bp output. ${_ISM_BUDGET_NOTE} Walk through the full role-based workflow: biologist proposes endogenous candidates with composite ranking, AI/ML scientist runs forward-pass on every candidate and the bounded ISM run, comp-biologist interprets motifs (default CisBP for zebrafish per revised §3.1) and emits has_blocking_issues, then assemble the master report. Log reasoning at every tool call.}"
M6_MAX_TURNS="${M6_MAX_TURNS:-40}"
M6_MODEL="${M6_MODEL:-claude-opus-4-7}"
# M6_CONFIRM=0 suppresses the DESIGN_PLAN_CONFIRMATION gate. Required in
# this batch context: query() one-shot mode returns empty for
# AskUserQuestion, so leaving the gate on causes the agent to stop before
# launching ISM (see examples/canonical_mhb_3seeds/m6_run_32058696/).
M6_CONFIRM="${M6_CONFIRM:-0}"

NO_CONFIRM_FLAG=""
if [ "${M6_CONFIRM}" = "0" ]; then
    NO_CONFIRM_FLAG="--no-confirm"
fi

# M6_CLARIFY=0 suppresses the CLARIFICATION_AT_START gate (D-6). Same
# query()-mode rationale as M6_CONFIRM: AskUserQuestion returns empty
# in batch context, so leaving the gate on stops the agent before
# delegation. Default 0 in batch — set M6_CLARIFY=1 only for
# interactive sanity checks.
M6_CLARIFY="${M6_CLARIFY:-0}"

NO_CLARIFY_FLAG=""
if [ "${M6_CLARIFY}" = "0" ]; then
    NO_CLARIFY_FLAG="--no-clarify"
fi

cd "${REPO_ROOT}"

echo
echo "--- launching agent ---"
echo "Prompt        : ${M6_PROMPT:0:160}..."
echo "Max turns     : ${M6_MAX_TURNS}"
echo "Model         : ${M6_MODEL}"
echo "ISM rounds    : ${M6_ISM_ROUNDS} (smoke test; full=100)"
echo "Confirm gate  : ${M6_CONFIRM} ${NO_CONFIRM_FLAG:+(suppressed)}"
echo "Clarify gate  : ${M6_CLARIFY} ${NO_CLARIFY_FLAG:+(suppressed)}"
echo "CisBP PWM dir : ${AGENTICCRE_CISBP_PWM_DIR}"
echo "Run dir       : ${RUN_DIR}"
echo

python -m scripts.m6_canonical.run_canonical_demo \
    --output-dir "${RUN_DIR}" \
    --prompt "${M6_PROMPT}" \
    --max-turns "${M6_MAX_TURNS}" \
    --model "${M6_MODEL}" \
    --organism zebrafish \
    ${NO_CONFIRM_FLAG} \
    ${NO_CLARIFY_FLAG} \
    --verbose 2>&1 | tee "${RUN_DIR}/driver.log"

EXIT_CODE=${PIPESTATUS[0]}

echo
echo "========================================"
echo "M6 driver exit code: ${EXIT_CODE}"
echo "Run dir            : ${RUN_DIR}"
echo "Slurm out          : logs/m6/slurm_${SLURM_JOB_ID:-local}.out"
echo "========================================"

exit ${EXIT_CODE}
